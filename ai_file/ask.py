from langchain.vectorstores import FAISS
from langchain.embeddings import OpenAIEmbeddings
from langchain.chat_models import ChatOpenAI

# 加载向量库
embeddings = OpenAIEmbeddings()
db = FAISS.load_local("vector_db", embeddings)

# 用户问题
query = input("请输入问题：")

# 检索
docs = db.similarity_search(query, k=3)

context = "\n".join([d.page_content for d in docs])

# 调用模型
llm = ChatOpenAI()

prompt = f"""
根据以下内容回答问题：

{context}

问题：
{query}
"""

response = llm.predict(prompt)

print(response)