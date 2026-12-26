"""Render the manually verified first-phase fixture snapshot; no network or updater."""
from datetime import datetime, timedelta, timezone
from html import escape
from itertools import groupby
from pathlib import Path
import json

ROOT = Path(__file__).resolve().parents[1]
CBF = "https://www.cbf.com.br/futebol-brasileiro/tabelas/copa-do-brasil/masculino/2027?documento=Tabela+Detalhada"
PDF = "https://stcbfsiteprdimgbrs.blob.core.windows.net/img-site/cdn/Tabela_Detalhada_1_Fase_Copa_do_Brasil_2027_7dabfb2ccb.pdf"
URL = "https://brasileiraoemrodadas.com.br/copa-do-brasil-2027/"
BRT = timezone(timedelta(hours=-3))

# CBF current table consulted 26/12/2026; PDF revision 16/12/2026.
# Ref, January day, Brasília time, home, away, stadium, city/UF, pending technical reports.
FIXTURES = (
    ("010", 5, "19:30", "União-TO", "Sport Sinop-MT", "Mirandão", "Araguaína-TO", False),
    ("012", 5, "19:30", "Capitão Poço-PA", "Atlético-PI", "Modelão", "Castanhal-PA", False),
    ("016", 5, "19:30", "Madureira-RJ", "Serra-ES", "Aniceto Moscoso", "Rio de Janeiro-RJ", True),
    ("020", 5, "19:30", "Marcílio Dias-SC", "Primavera-SP", "Hercílio Luz", "Itajaí-SC", True),
    ("014", 5, "21:30", "Capivariano-SP", "Bataguassu-MS", "Carlos Colnaghi", "Capivari-SP", True),
    ("001", 6, "19:30", "Vitória-ES", "Porto-BA", "Salvador Costa", "Vitória-ES", True),
    ("004", 6, "19:30", "Rondoniense-RO", "Rio Branco-AC", "Cassolão", "Rolim de Moura-RO", True),
    ("005", 6, "19:30", "Castanhal-PA", "São José-AP", "Modelão", "Castanhal-PA", False),
    ("006", 6, "19:30", "Icasa-CE", "Decisão-PE", "Mauro Sampaio", "Juazeiro do Norte-CE", False),
    ("008", 6, "19:30", "CSE-AL", "Potiguar-RN", "Juca Sampaio", "Palmeira dos Índios-AL", True),
    ("009", 6, "19:30", "Agro-GO", "Baré-RR", "Luiz Benedito", "Ouvidor-GO", True),
    ("011", 6, "19:30", "Paraná-PR", "Novo Hamburgo-RS", "Vila Capanema", "Curitiba-PR", False),
    ("013", 6, "19:30", "Jequié-BA", "North-MG", "Waldomiro Borges", "Jequié-BA", True),
    ("017", 6, "19:30", "Naviraiense-MS", "São Joseense-PR", "Virotão", "Naviraí-MS", False),
    ("018", 6, "21:30", "Bangu-RJ", "União São João-SP", "Moça Bonita", "Rio de Janeiro-RJ", False),
    ("007", 7, "19:30", "Cametá-PA", "Oratório-AP", "Parque do Bacurau", "Cametá-PA", True),
    ("015", 7, "19:30", "Sobradinho-DF", "Anapolina-GO", "Augustinho Lima", "Sobradinho-DF", True),
    ("019", 7, "19:30", "URT-MG", "Boavista-RJ", "Arena DB", "Patos de Minas-MG", False),
    ("002", 7, "21:30", "Ji-Paraná-RO", "Galvez-AC", "Biancão", "Ji-Paraná-RO", False),
    ("003", 7, "21:30", "Luverdense-MT", "Gurupi-TO", "Passo das Emas", "Lucas do Rio Verde-MT", True),
)


def kickoff(day, hour):
    return datetime.fromisoformat(f"2027-01-{day:02d}T{hour}:00").replace(tzinfo=BRT)


def game(row):
    ref, day, hour, home, away, stadium, city, pending = row
    venue_note = ' <small>· Laudos técnicos pendentes (CBF)</small>' if pending else ''
    return f'''<article class="lib-game" id="jogo-{ref}">
<div><span>Jogo {ref}</span><small>Primeira fase</small></div>
<time datetime="{kickoff(day, hour).isoformat()}">{hour} <small>Brasília</small></time>
<div class="lib-game-teams"><span class="lib-team">{escape(home)}</span><strong>×<small>Agendado</small></strong><span class="lib-team">{escape(away)}</span></div>
<div><strong>{escape(stadium)}</strong><small> · {escape(city)}</small>{venue_note}</div>
</article>'''


def render():
    groups = []
    weekdays = {5: "Terça-feira", 6: "Quarta-feira", 7: "Quinta-feira"}
    for day, rows in groupby(FIXTURES, key=lambda row: row[1]):
        games = list(rows)
        groups.append(f'''<section class="br-section" id="dia-{day}" aria-labelledby="titulo-{day}"><div class="br-shell"><div class="br-section-head"><div><p class="br-kicker">{len(games)} jogos agendados</p><h2 id="titulo-{day}">{day:02d}/01 · {weekdays[day]}</h2></div></div><div class="lib-games">''' + '\n'.join(map(game, games)) + '</div></div></section>')
    meta = json.dumps({"@context": "https://schema.org", "@type": "CollectionPage", "name": "Copa do Brasil 2027 – primeira fase", "url": URL}, ensure_ascii=False)
    return f'''<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Copa do Brasil 2027: jogos da primeira fase | Rodada a Rodada</title><meta name="description" content="Confira os 20 confrontos da primeira fase da Copa do Brasil 2027, de 5 a 7 de janeiro, com horários de Brasília e estádios."><meta name="theme-color" content="#17120a"><link rel="canonical" href="{URL}"><meta property="og:title" content="Copa do Brasil 2027: primeira fase"><meta property="og:description" content="Datas, horários e estádios dos jogos de 5 a 7 de janeiro."><meta property="og:url" content="{URL}"><meta property="og:type" content="website"><meta property="og:locale" content="pt_BR"><link rel="stylesheet" href="../style.css"><link rel="stylesheet" href="fixtures.css"><script type="application/ld+json">{meta}</script></head>
<body class="br-page lib-page cdb-page"><a class="skip-link" href="#conteudo">Pular para o conteúdo</a>
<header class="br-header"><div class="br-shell br-nav"><a class="br-brand" href="../index.html" aria-label="Rodada a Rodada — página inicial"><span>R/R</span><strong>Rodada a Rodada</strong></a><nav aria-label="Navegação principal" data-no-create-card><a href="../brasileirao/classificacao-rodada-a-rodada.html">Brasileirão</a><a href="../libertadores/">Libertadores</a><a href="#dia-5">Jogos 2027</a><a href="../copa-do-brasil/">Copa do Brasil 2026 (arquivo)</a></nav></div></header>
<main id="conteudo"><section class="lib-hero"><div class="br-shell lib-hero-grid"><div><p class="br-kicker">Copa do Brasil · 2027</p><h1>Começa a Copa.</h1><p>Calendário da primeira fase: 20 confrontos de 5 a 7 de janeiro. Todos os horários são de Brasília (UTC−3).</p><div class="br-actions"><a class="br-button br-button-hot" href="#dia-5">05/01</a><a class="br-button" href="#dia-6">06/01</a><a class="br-button" href="#dia-7">07/01</a></div></div><aside><span>Temporada</span><strong>2027</strong><p>Abertura: 05/01 às 19h30</p></aside></div></section>
<section class="lib-stats"><div class="br-shell"><article><strong>20</strong><span>jogos da primeira fase</span></article><article><strong>40</strong><span>clubes na primeira fase</span></article><article><strong>3</strong><span>dias de jogos</span></article><article><strong>19h30</strong><span>primeiro horário de Brasília</span></article></div></section>
{''.join(groups)}
<section class="br-section lib-soft" id="fontes"><div class="br-shell"><h2>Sobre a programação</h2><p>Consulta à tabela da CBF em 26/12/2026. Esta página apresenta apenas a programação publicada da primeira fase, não placares ao vivo. Não há resultados nem fases posteriores neste painel.</p><p>Todos os locais estão sujeitos a alterações. Os estádios sinalizados com laudos técnicos pendentes no PDF da CBF podem ser substituídos, ter a data alterada ou receber jogos com portões fechados caso a documentação não seja regularizada.</p><p>Fontes: <a href="{CBF}">tabela oficial da CBF</a> · <a href="{PDF}">PDF oficial da primeira fase (16/12/2026)</a>.</p><p><a href="../copa-do-brasil/">Consultar temporada 2026 (arquivo)</a></p></div></section></main>
<footer class="br-footer"><div class="br-shell"><strong>Rodada a Rodada · Copa do Brasil 2027</strong><p>Calendário estático com base em dados públicos da CBF.</p><div><a href="../projetos.html">Projetos</a><a href="../about.html">Sobre Felipe Landim</a><a href="../privacy.html">Privacidade</a></div></div></footer><script src="../site.js?v=copa2027-nav-1" defer></script></body></html>
'''


if __name__ == "__main__":
    (ROOT / "copa-do-brasil-2027" / "index.html").write_text(render(), encoding="utf-8")
