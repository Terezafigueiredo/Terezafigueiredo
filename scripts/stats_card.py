"""Gera os cartões de atividade do perfil (claro/escuro, PT/EN) a partir da API GraphQL do GitHub.

Uso: GITHUB_TOKEN=... python scripts/stats_card.py <usuario> <pasta_saida>
Só usa dados públicos: repositórios próprios (sem forks) e contribuições do último ano.
"""
import json
import os
import sys
import urllib.request
from html import escape

QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection { contributionCalendar { totalContributions } }
    repositories(ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC, first: 100) {
      totalCount
      nodes { languages(first: 10, orderBy: {field: SIZE, direction: DESC}) { edges { size node { name } } } }
    }
  }
}
"""

TEMAS = {
    "dark": {"bg": "#300427", "borda": "#7A2A6E", "texto": "#FBF5EE", "suave": "#D9B8CF", "trilho": "#4A0D45", "destaque": "#FAB65B"},
    "light": {"bg": "#FBF5EE", "borda": "#E8C9DC", "texto": "#300427", "suave": "#7A4C6E", "trilho": "#F1DDE8", "destaque": "#A8691E"},
}
CORES = ["#FAB65B", "#ED66AF", "#C38BE8", "#FCCD95", "#B8327A", "#E9A5D0", "#9D6BD6", "#D98E3A"]
# Notebooks guardam gráficos e saídas dentro do arquivo e inflam o volume de código; ficam fora da conta.
IGNORAR = {"Jupyter Notebook"}
MAX_LINGUAGENS = 8
RENOMEAR = {"PLpgSQL": "PL/pgSQL"}
TEXTOS = {
    "pt": ("Contribuições no último ano", "Repositórios públicos", "Distribuição do código por linguagem (sem notebooks)"),
    "en": ("Contributions in the last year", "Public repositories", "Code distribution by language (excluding notebooks)"),
}
FONTE = "'Segoe UI', Inter, -apple-system, Helvetica, Arial, sans-serif"


def buscar(login, token):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": login}}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        dados = json.load(resp)
    if "errors" in dados:
        raise SystemExit(f"Erro da API: {dados['errors']}")
    user = dados["data"]["user"]
    linguagens = {}
    for repo in user["repositories"]["nodes"]:
        for edge in repo["languages"]["edges"]:
            nome = RENOMEAR.get(edge["node"]["name"], edge["node"]["name"])
            if nome in IGNORAR:
                continue
            linguagens[nome] = linguagens.get(nome, 0) + edge["size"]
    total = sum(linguagens.values()) or 1
    top = sorted(linguagens.items(), key=lambda kv: kv[1], reverse=True)[:MAX_LINGUAGENS]
    return {
        "contribuicoes": user["contributionsCollection"]["contributionCalendar"]["totalContributions"],
        "repos": user["repositories"]["totalCount"],
        "linguagens": [(nome, tamanho / total) for nome, tamanho in top],
    }


def svg(stats, tema, idioma):
    t, (r_contrib, r_repos, r_ling) = TEMAS[tema], TEXTOS[idioma]
    barra, x = "", 40
    for i, (_, frac) in enumerate(stats["linguagens"]):
        w = max(frac * 520, 3)
        barra += f'<rect x="{x:.1f}" y="150" width="{w:.1f}" height="10" fill="{CORES[i]}"/>'
        x += w
    legenda = ""
    for i, (nome, frac) in enumerate(stats["linguagens"]):
        col, lin = i % 4, i // 4
        lx, ly = 40 + col * 135, 190 + lin * 26
        legenda += (f'<circle cx="{lx + 5}" cy="{ly - 5}" r="5" fill="{CORES[i]}"/>'
                    f'<text x="{lx + 16}" y="{ly}" font-size="13" fill="{t["texto"]}">{escape(nome)} '
                    f'<tspan fill="{t["suave"]}">{frac * 100:.0f}%</tspan></text>')
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 250" width="600" height="250" font-family="{FONTE}" role="img" aria-label="{escape(r_contrib)}: {stats["contribuicoes"]}">
<rect x="1" y="1" width="598" height="248" rx="16" fill="{t["bg"]}" stroke="{t["borda"]}"/>
<text x="40" y="66" font-size="36" font-weight="700" fill="{t["destaque"]}">{stats["contribuicoes"]}</text>
<text x="40" y="90" font-size="14" fill="{t["suave"]}">{escape(r_contrib)}</text>
<text x="320" y="66" font-size="36" font-weight="700" fill="{t["destaque"]}">{stats["repos"]}</text>
<text x="320" y="90" font-size="14" fill="{t["suave"]}">{escape(r_repos)}</text>
<text x="40" y="134" font-size="13" fill="{t["suave"]}">{escape(r_ling)}</text>
<clipPath id="b"><rect x="40" y="150" width="520" height="10" rx="5"/></clipPath>
<rect x="40" y="150" width="520" height="10" rx="5" fill="{t["trilho"]}"/>
<g clip-path="url(#b)">{barra}</g>
{legenda}
</svg>'''


def main():
    login, saida = sys.argv[1], sys.argv[2]
    stats = buscar(login, os.environ["GITHUB_TOKEN"])
    os.makedirs(saida, exist_ok=True)
    for tema in TEMAS:
        for idioma in TEXTOS:
            sufixo = "" if idioma == "pt" else "-en"
            with open(os.path.join(saida, f"stats-{tema}{sufixo}.svg"), "w", encoding="utf-8") as f:
                f.write(svg(stats, tema, idioma))
    print(json.dumps(stats, ensure_ascii=False))


if __name__ == "__main__":
    main()
