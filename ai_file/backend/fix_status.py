import chromadb
client = chromadb.PersistentClient(path='chroma_db')
coll = client.get_collection('documents')
print('向量数量:', coll.count())
print('样例:', coll.get(limit=2))