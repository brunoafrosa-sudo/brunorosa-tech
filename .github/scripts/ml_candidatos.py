#!/usr/bin/env python3
"""Gera a lista diaria de CANDIDATOS de ofertas a partir da API do Mercado Livre.

So sugere: preco, frete, reputacao e foto continuam sendo conferidos na pagina do anuncio.
Le ML_CLIENT_ID / ML_CLIENT_SECRET do ambiente (nunca imprime o token).
Historico/saturacao: docs/afiliados/historico-posts.csv (colunas: tipo;palavra;data;preco;obs).
"""
import csv, datetime as dt, json, os, re, sys, urllib.parse, urllib.request

API = "https://api.mercadolibre.com"
N = int(os.environ.get("N") or 5)
HIST = os.environ.get("HISTORICO", "docs/afiliados/historico-posts.csv")
DIAS_RECENTE = 30

# --- Passo 0 automatico: o que nao pode ser divulgado no ML (nao e lista de gosto) ---
BLOQUEIO_DOMINIO = re.compile(
    r"ANTIPARASITIC|PRESCRIPTION|MEDICINE|MEDICATION|PHARMA|INSULIN|SYRINGE|NEEDLE|"
    r"PREPAID|GIFT_CARD|DIGITAL_|SUBSCRIPTION|LOTTERY|TICKET", re.I)
BLOQUEIO_NOME = re.compile(
    r"bravecto|nexgard|simparic|antipulgas|carrapaticida|verm[ií]fugo|insulina|seringa|"
    r"medicamento|rem[eé]dio|cart[aã]o presente|gift ?card|c[oó]digo digital|\(digital\)|"
    r"licen[cç]a|assinatura|\busad[oa]\b|seminov|recondicionad|recall", re.I)
CATEGORIA_PROIBIDA = re.compile(r"Ve[ií]culos|Im[oó]veis|Servi[cç]os|Carros", re.I)


def req(path, token=None, data=None):
    headers = {"accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    body = None
    if data is not None:
        body = urllib.parse.urlencode(data).encode()
        headers["content-type"] = "application/x-www-form-urlencoded"
    r = urllib.request.Request(API + path, data=body, headers=headers)
    try:
        with urllib.request.urlopen(r, timeout=30) as resp:
            return json.load(resp)
    except Exception as e:  # noqa: BLE001
        print(f"aviso: {path.split('?')[0]} falhou ({type(e).__name__})", file=sys.stderr)
        return None


def token():
    cid, sec = os.environ.get("ML_CLIENT_ID"), os.environ.get("ML_CLIENT_SECRET")
    if not cid or not sec:
        sys.exit("Secrets ML_CLIENT_ID/ML_CLIENT_SECRET ausentes.")
    r = req("/oauth/token", data={"grant_type": "client_credentials", "client_id": cid, "client_secret": sec})
    if not r or "access_token" not in r:
        sys.exit("Falha ao obter token.")
    print(f"::add-mask::{r['access_token']}")
    return r["access_token"]


def le_historico():
    regras = []
    if not os.path.exists(HIST):
        return regras
    with open(HIST, newline="", encoding="utf-8") as f:
        linhas = [l for l in f if l.strip() and not l.lstrip().startswith("#")]
    for row in csv.DictReader(linhas, delimiter=";"):
        try:
            regras.append({"tipo": row["tipo"].strip().lower(), "re": re.compile(row["palavra"].strip(), re.I),
                           "data": (row.get("data") or "").strip(), "preco": (row.get("preco") or "").strip(),
                           "obs": (row.get("obs") or "").strip()})
        except Exception:  # noqa: BLE001
            continue
    return regras


def classifica(dominio, nome, regras):
    """Retorna (secao, nota). secao: bloqueado | baixa | repetido | novo."""
    if BLOQUEIO_DOMINIO.search(dominio):
        return "bloqueado", f"dominio {dominio}"
    m = BLOQUEIO_NOME.search(nome)
    if m:
        return "bloqueado", f"termo '{m.group(0)}'"
    hoje = dt.date.today()
    for r in regras:
        if not r["re"].search(f"{nome} {dominio}"):
            continue
        if r["tipo"] in ("esgotada", "encerrada"):
            return "baixa", f"{r['tipo']}: {r['obs'] or r['re'].pattern}"
        if r["tipo"] == "post":
            try:
                d = dt.date.fromisoformat(r["data"])
                if (hoje - d).days <= DIAS_RECENTE:
                    preco = f" por R$ {r['preco']}" if r["preco"] else ""
                    return "repetido", f"postado em {d:%d/%m}{preco}; so repetir se o preco atual for MELHOR"
            except ValueError:
                pass
    return "novo", ""


def main():
    tk = token()
    regras = le_historico()
    hoje = dt.datetime.now(dt.timezone(dt.timedelta(hours=-3)))
    out = [f"# Candidatos ML - {hoje:%d/%m/%Y}", "",
           "_Somente sugestoes. Validar passo 0, preco, frete, reputacao e foto na pagina do anuncio._",
           "_Teto de 2 sugestoes por categoria; 'novo' vem antes de 'repetido'; saturadas ficam em prioridade baixa._", ""]
    tr = req("/trends/MLB", tk) or []
    out += ["## Tendencias (geral)"] + [f"- {t['keyword']}" for t in tr[:15]] + [""]
    cats = req("/sites/MLB/categories", tk) or []
    bloqueados, total = [], 0
    for c in cats:
        if CATEGORIA_PROIBIDA.search(c["name"]):
            continue
        hl = req(f"/highlights/MLB/category/{c['id']}", tk) or {}
        ids = [x["id"] for x in (hl.get("content") or []) if x.get("type") == "PRODUCT"][:N]
        itens = {"novo": [], "repetido": [], "baixa": []}
        for pid in ids:
            p = req(f"/products/{pid}", tk) or {}
            nome, dom = p.get("name") or "?", p.get("domain_id") or "?"
            secao, nota = classifica(dom, nome, regras)
            total += 1
            if secao == "bloqueado":
                bloqueados.append(f"- [{dom}] {nome} ({pid}) - categoria {c['name']} - {nota}")
                continue
            itens[secao].append(f"[{dom}] {nome} ({pid})" + (f" - {nota}" if nota else ""))
        out.append(f"## {c['name']} ({c['id']})")
        sug = (itens["novo"] + itens["repetido"])
        if not sug and not itens["baixa"]:
            out.append("- (sem candidatos)")
        for i, s in enumerate(sug):
            out.append(f"- {'**sugerido**' if i < 2 else 'reserva'}: {s}")
        for s in itens["baixa"]:
            out.append(f"- prioridade baixa: {s}")
        out.append("")
    out += ["## Bloqueados pelo passo 0 (nao divulgar sem revisar)"] + (bloqueados or ["- (nenhum)"]) + [""]
    out.append(f"_{total} produtos analisados, {len(bloqueados)} bloqueados._")
    texto = "\n".join(out) + "\n"
    open("candidatos.md", "w", encoding="utf-8").write(texto)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8").write(texto)
    print("=== INICIO candidatos.md ===\n" + texto + "=== FIM ===")


if __name__ == "__main__":
    main()
