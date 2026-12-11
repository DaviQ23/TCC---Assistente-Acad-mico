"""Fila limitada para devolver texto sem reter uma segunda cópia do stream inteiro."""
import json
import queue
import threading
import time
from fastapi import HTTPException

def events(execute, serialize):
    messages=queue.Queue(maxsize=8)
    cancelled=threading.Event()
    sentinel=object()

    def send(message):
        while not cancelled.is_set():
            try:messages.put(message,timeout=.1);return
            except queue.Full:continue
        raise InterruptedError('Cliente desconectado')

    def produce():
        pending=[];length=0;last_emit=0
        def on_token(text):
            nonlocal length,last_emit
            if cancelled.is_set():raise InterruptedError('Cliente desconectado')
            pending.append(text);length+=len(text)
            now=time.monotonic()
            if length>=64 or now-last_emit>=.05:
                send({'type':'token','text':''.join(pending)})
                pending.clear();length=0;last_emit=now
        try:
            record=execute(on_token)
            if pending:send({'type':'token','text':''.join(pending)})
            send({'type':'result','record':serialize(record)})
        except InterruptedError:pass
        except Exception as exc:
            # Detalhes de caminhos/arquivos do servidor não são enviados ao navegador.
            detail=exc.detail if isinstance(exc,HTTPException) else str(exc) if isinstance(exc,ValueError) else 'Falha na execução local. Confira o terminal e a disponibilidade do modelo.'
            try:send({'type':'error','detail':detail})
            except InterruptedError:pass
        finally:
            try:send(sentinel)
            except InterruptedError:pass

    worker=threading.Thread(target=produce,daemon=True);worker.start()
    try:
        while True:
            message=messages.get()
            if message is sentinel:break
            yield json.dumps(message,ensure_ascii=False)+'\n'
    finally:
        cancelled.set()
