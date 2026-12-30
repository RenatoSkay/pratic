def responder(sistema, msgs):
    erros = []
    for nome, k, fn in PROVEDORES:
        if not chave(k):
            erros.append(f"{nome}: chave não encontrada")
            continue
        try:
            return fn(sistema, msgs), nome
        except Exception as e:
            erros.append(f"{nome}: {str(e)[:150]}")
    raise RuntimeError(" | ".join(erros))
