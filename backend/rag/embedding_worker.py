"""Worker CPU executado com o mesmo Python da API; nunca importa FAISS."""
import json
from pathlib import Path
import sys
import traceback


def token_windows(tokenizer, text, max_length):
    """Gera todas as janelas já com tokens especiais; sem decode/re-tokenização."""
    if not tokenizer.is_fast:
        raise ValueError("O encoder requer um tokenizer fast para preservar todos os subtrechos")
    encoded = tokenizer(
        text, add_special_tokens=True, truncation=True, max_length=max_length,
        stride=0, return_overflowing_tokens=True, padding=False,
    )
    windows = []
    for index, ids in enumerate(encoded["input_ids"]):
        if len(ids) > max_length:
            raise ValueError("Tokenizer excedeu o limite de tokens do encoder")
        windows.append({name: encoded[name][index]
                        for name in tokenizer.model_input_names if name in encoded})
    return windows


def encode_local(texts, model_name):
    import numpy as np
    import torch
    from sentence_transformers import SentenceTransformer
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    model = SentenceTransformer(model_name, local_files_only=True, device="cpu")
    model.eval()
    result = []
    with torch.inference_mode():
        for text in texts:
            windows = token_windows(model.tokenizer, text, int(model.max_seq_length))
            vectors = []
            for start in range(0, len(windows), 4):
                features = model.tokenizer.pad(windows[start:start + 4], padding=True, return_tensors="pt")
                features = {key: value.to("cpu") for key, value in features.items()}
                embedding = model(features)["sentence_embedding"]
                vectors.append(torch.nn.functional.normalize(embedding, p=2, dim=1))
            vector = torch.cat(vectors).mean(dim=0)
            vector = torch.nn.functional.normalize(vector, p=2, dim=0)
            result.append(vector.cpu().numpy())
    return np.asarray(result, dtype="float32")


def main():
    source, output, error = map(Path, sys.argv[1:])
    try:
        import numpy as np
        payload = json.loads(source.read_text(encoding="utf-8"))
        np.save(output, encode_local(payload["texts"], payload["model"]), allow_pickle=False)
    except Exception as exc:
        traceback.print_exc()
        error.write_text(json.dumps({"detail":
            f"Falha no encoder local ({type(exc).__name__}): {exc}. "
            "Confira as dependências e o modelo preparado; nenhum download é feito durante o processamento."}, ensure_ascii=False), encoding="utf-8")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
