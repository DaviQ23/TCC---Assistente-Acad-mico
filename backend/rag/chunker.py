def chunk_pages(pages, document_id, document, size=350, overlap=60):
    if not 0 <= overlap < size: raise ValueError("Sobreposição inválida")
    chunks=[]
    for page in pages:
        words=page["text"].split()
        for start in range(0,len(words),size-overlap):
            chunks.append({"id":f"{document_id}:p{page['page']}:{start}","document_id":document_id,
                           "document":document,"page":page["page"],"text":" ".join(words[start:start+size])})
            if start+size>=len(words): break
    return chunks
