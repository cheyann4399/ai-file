"""
RAG 查询服务：向量检索 + 大模型生成
"""
import json
import logging
import time
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional, Tuple

from services.rag_pipeline import _get_chroma, _get_model

logger = logging.getLogger(__name__)

COLLECTION_NAME = "documents"
TOP_K = 10


def _get_query_embedding(query: str) -> List[float]:
    """对查询文本向量化"""
    model = _get_model()
    emb = model.encode([query], normalize_embeddings=True)
    return emb[0].tolist()


def search_chroma(query: str) -> Tuple[List[str], List[Dict[str, Any]]]:
    """
    向量检索 Top-K 相关片段。
    返回 (documents, metadatas)。
    """
    client = _get_chroma()
    try:
        coll = client.get_collection(COLLECTION_NAME)
    except Exception as e:
        logger.warning("Chroma collection not found: %s", e)
        return [], []

    total = coll.count()
    if total == 0:
        return [], []

    emb = _get_query_embedding(query)
    res = coll.query(
        query_embeddings=[emb],
        n_results=min(TOP_K, total),
        include=["documents", "metadatas"],
    )
    docs = res.get("documents", [[]])[0] or []
    metas = res.get("metadatas", [[]])[0] or []
    return docs, metas


def _call_qwen(api_key: str, messages: List[Dict[str, str]], max_tokens: int = 1024) -> Tuple[bool, str]:
    """调用通义千问生成"""
    try:
        from dashscope import Generation

        resp = Generation.call(
            api_key=api_key.strip(),
            model="qwen-turbo",
            messages=messages,
            result_format="message",
            max_tokens=max_tokens,
        )
        if resp.status_code == 200:
            text = resp.output.choices[0].message.content
            return True, text or ""
        return False, resp.message or f"接口异常(code={resp.code})"
    except Exception as e:
        logger.warning("Qwen call error: %s", e)
        return False, f"调用失败: {str(e)}"


def _call_wenxin(api_key: str, secret_key: str, messages: List[Dict[str, str]], max_tokens: int = 1024) -> Tuple[bool, str]:
    """调用文心一言生成"""
    try:
        token_url = (
            "https://aip.baidubce.com/oauth/2.0/token"
            f"?grant_type=client_credentials&client_id={api_key.strip()}&client_secret={secret_key.strip()}"
        )
        req = urllib.request.Request(token_url, method="POST")
        with urllib.request.urlopen(req, timeout=10) as r:
            data = json.loads(r.read().decode())
        token = data.get("access_token")
        if not token:
            return False, data.get("error_description", "获取 token 失败")

        # 转换为文心格式
        wenxin_messages = []
        for m in messages:
            wenxin_messages.append({"role": m["role"], "content": m["content"]})

        chat_url = f"https://aip.baidubce.com/rpc/2.0/ai_custom/v1/wenxinworkshop/chat/eb-instant?access_token={token}"
        body = json.dumps(
            {"messages": wenxin_messages, "temperature": 0.3, "max_output_tokens": max_tokens}
        ).encode()
        chat_req = urllib.request.Request(
            chat_url,
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(chat_req, timeout=30) as r:
            out = json.loads(r.read().decode())
        if "result" in out:
            return True, out["result"]
        if "choices" in out and out["choices"]:
            return True, out["choices"][0].get("message", {}).get("content", "")
        return False, out.get("error_msg", "接口异常")
    except urllib.error.HTTPError as e:
        body = e.read().decode() if e.fp else ""
        try:
            err = json.loads(body)
            return False, err.get("error_msg", body)[:500]
        except Exception:
            return False, f"HTTP {e.code}"
    except Exception as e:
        logger.warning("Wenxin call error: %s", e)
        return False, f"调用失败: {str(e)}"


def _build_prompt(query: str, snippets: List[str], file_names: List[str]) -> str:
    """构建发给大模型的 Prompt，强调结构化思考与严谨推理，并增强片段上下文"""
    # 对片段做轻量增强：如果看起来像表格（包含分隔符），补充列含义说明，方便模型理解结构化数据
    enhanced_snippets: List[str] = []
    for s in snippets[:8]:
        if "|" in s:
            header_hint = "【表格数据，列通常为：品类 | 产品名称 | 价格/单价 | 数量 | 日期 | 公司/客户】\n"
            enhanced_snippets.append(header_hint + s)
        else:
            enhanced_snippets.append(s)

    refs = "\n\n".join([f"【片段 {i+1}】\n{s}" for i, s in enumerate(enhanced_snippets)])
    sources = "、".join(list(dict.fromkeys(file_names))[:8])
    return f"""你是文档数据分析助手，你的核心任务是基于用户提供的参考片段，精准回答用户提出的问题。你必须确保答案准确、有据，并清晰地展示数据来源。

请按照以下步骤在内心完成思考（你的最终回答中不应包含这些思考过程，而应直接给出答案）：

1.  理解问题：识别用户查询的核心目标（例如：筛选、统计、比较、汇总某一具体指标），并提取所有关键条件（如时间范围、金额阈值、产品名称、公司名称等）。
2.  定位数据：在提供的“参考片段”中，逐一寻找与步骤1中识别出的每个条件相关的数据片段。在心中标注出你所使用的每个片段的编号。
3.  计算与筛选：对定位到的数据进行必要的处理。
时间处理：例如，“第三季度”对应7月、8月、9月。
数值计算：例如，“销售额”通常由“价格”×“数量”得出。“回款金额”需在数据中直接查找或加和相关字段。
条件筛选：例如，找出所有“销售额”大于100万的记录。

4.  组织答案：基于以上步骤的结果，组织你的最终答案。答案必须包含具体的数值、列表或明确的结论，并注明这些信息来源于哪个或哪几个参考片段（格式如：据片段1、片段3）。

表格字段说明（供你在计算时参考使用）：
销售额：通常由“价格”（或“单价”）与“数量”相乘得出。若片段中直接给出，则直接使用。
日期：请注意日期格式，用于筛选特定时间段（如某年、某季度）。
金额类字段：如“合同金额”、“回款金额”等，请注意其数值和单位，用于比较或求和。

输出要求：
如果问题能从参考片段中推导出答案，必须给出具体数值、列表或结论，并附带数据来源。
如果经过严格筛选和计算，确认参考片段中完全没有满足条件的数据，则回答“未找到相关数据”，并简要说明是哪个关键条件无法满足。
回答应简洁、自然，使用中文。不要在答案中陈述你的思考步骤。
参考片段来源：{sources}

参考片段：
{refs}

用户问题：{query}

请直接给出最终答案（如有数据请写出具体数值和来源）；不要在答案中暴露你的思考步骤："""


def run_rag_query(
    query: str,
    api_config: Dict[str, Any],
) -> Tuple[str, List[Dict[str, Any]], float]:
    """
    执行完整 RAG 查询。
    api_config: {"vendor": "qwen"|"wenxin", "api_key": ..., "secret_key": ...}
    返回 (answer, sources, elapsed_seconds)。
    sources: [{"file_name": str, "snippet": str}, ...]
    """
    start = time.time()

    # 1. searching: 向量检索
    logger.info("[RAG] status=searching, 向量检索 Top-%d 相关片段", TOP_K)
    docs, metas = search_chroma(query)
    if not docs:
        return "未找到相关数据，请确认已上传并处理过相关文档。", [], round(time.time() - start, 2)

    # 2. 构建 sources
    file_names = [m.get("file_name", "未知") for m in metas]
    sources = [{"file_name": fn, "snippet": doc[:500]} for fn, doc in zip(file_names, docs)]

    # 3. processing: 构建 prompt 并调用 LLM
    logger.info("[RAG] status=processing, 调用大模型生成答案")
    prompt = _build_prompt(query, docs, file_names)
    vendor = api_config.get("vendor", "qwen")
    if vendor == "qwen":
        ok, answer = _call_qwen(api_config.get("api_key", ""), [{"role": "user", "content": prompt}])
    elif vendor == "wenxin":
        ok, answer = _call_wenxin(
            api_config.get("api_key", ""),
            api_config.get("secret_key", ""),
            [{"role": "user", "content": prompt}],
        )
    else:
        return "不支持的厂商配置", sources, round(time.time() - start, 2)

    elapsed = round(time.time() - start, 2)
    if ok:
        logger.info("[RAG] status=done, 耗时 %.2fs", elapsed)
    else:
        logger.warning("[RAG] status=error, %s", answer)
    if not ok:
        return f"API 调用失败：{answer}", sources, elapsed
    return answer.strip() or "未生成有效答案", sources, elapsed
