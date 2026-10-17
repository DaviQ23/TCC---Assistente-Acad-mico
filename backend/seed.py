from . import storage
QUESTIONS={
"Factual":["O que é Retrieval-Augmented Generation (RAG)?","Qual é a função dos embeddings na recuperação de documentos?","O que caracteriza um modelo de linguagem quantizado?","Como a similaridade de cosseno é utilizada na busca vetorial?","Qual é a função da sobreposição entre chunks?"],
"Síntese":["Quais benefícios e limitações do RAG são apresentados nos artigos?","Como os artigos relacionam tamanho do modelo e consumo de memória?","Quais etapas compõem um pipeline de RAG segundo os documentos?","Quais critérios os artigos propõem para avaliar respostas de LLMs?","Quais estratégias podem reduzir o custo computacional de um assistente local?"],
"Interpretativa":["Em quais condições o RAG pode não melhorar uma resposta científica?","Como a escolha do tamanho dos chunks pode afetar a qualidade das respostas?","Que limitações metodológicas surgem ao testar uma LLM em apenas um computador?","Como trechos irrelevantes recuperados podem influenciar a resposta do modelo?","Que evidências seriam necessárias para sustentar a viabilidade de uma LLM local com RAG?"]}
def initialize():
    if storage.get("meta","seed"): return
    for category,items in QUESTIONS.items():
        for i,q in enumerate(items):
            ident=f"{category}-{i+1}"
            storage.save("questions",ident,{"id":ident,"question":q,"category":category,"expected_answer":"","reference_document":"","reference_page":None,"notes":"Pergunta inicial: adaptar e validar com os artigos selecionados."})
    storage.save("meta","seed",{"done":True})
