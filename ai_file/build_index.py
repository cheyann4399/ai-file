from langchain.document_loaders import DirectoryLoader
from langchain.text_splitter import CharacterTextSplitter
from langchain.vectorstores import FAISS
from langchain.embeddings import OpenAIEmbeddings

# 1 读取文件
loader = DirectoryLoader("data")
documents = loader.load()

# 2 切分文本
text_splitter = CharacterTextSplitter(
    chunk_size=500,
    chunk_overlap=50
)
docs = text_splitter.split_documents(documents)

# 3 向量化
embeddings = OpenAIEmbeddings()

# 4 建立向量库
db = FAISS.from_documents(docs, embeddings)

# 5 保存
db.save_local("vector_db")

print("索引构建完成")