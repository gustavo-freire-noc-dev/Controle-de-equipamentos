import argparse
import html
import sqlite3
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit

SCHEMA = """
CREATE TABLE IF NOT EXISTS equipamento (
    id INTEGER PRIMARY KEY,
    codigo TEXT NOT NULL COLLATE NOCASE UNIQUE,
    nome TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS solicitante (
    id INTEGER PRIMARY KEY,
    nome TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS emprestimo (
    id INTEGER PRIMARY KEY,
    equipamento_id INTEGER NOT NULL REFERENCES equipamento(id),
    solicitante_id INTEGER NOT NULL REFERENCES solicitante(id),
    retirada TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    devolucao TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS emprestimo_aberto
ON emprestimo(equipamento_id) WHERE devolucao IS NULL;
"""

def conectar(arquivo):
    banco = sqlite3.connect(arquivo)
    banco.row_factory = sqlite3.Row
    banco.execute("PRAGMA foreign_keys = ON")
    return banco

def cadastrar_equipamento(banco, codigo, nome):
    if not codigo or not nome:
        raise ValueError("Preencha o código e o nome do equipamento.")
    try:
        banco.execute("INSERT INTO equipamento (codigo, nome) VALUES (?, ?)", (codigo, nome))
    except sqlite3.IntegrityError as erro:
        raise ValueError("Já existe um equipamento com esse código.") from erro

def registrar_emprestimo(banco, equipamento, solicitante):
    if not equipamento.isdecimal() or not solicitante.isdecimal():
        raise ValueError("Selecione um equipamento e um solicitante.")
    if not banco.execute("SELECT id FROM equipamento WHERE id = ?", (equipamento,)).fetchone():
        raise ValueError("Equipamento inválido.")
    if not banco.execute("SELECT id FROM solicitante WHERE id = ?", (solicitante,)).fetchone():
        raise ValueError("Solicitante inválido.")
    try:
        banco.execute(
            "INSERT INTO emprestimo (equipamento_id, solicitante_id) VALUES (?, ?)",
            (equipamento, solicitante),
        )
    except sqlite3.IntegrityError as erro:
        raise ValueError("O equipamento já está emprestado.") from erro

def registrar_devolucao(banco, identificador):
    resultado = banco.execute(
        "UPDATE emprestimo SET devolucao = datetime('now','localtime') "
        "WHERE id = ? AND devolucao IS NULL", (identificador,),
    )
    if resultado.rowcount == 0:
        raise ValueError("Empréstimo em aberto não encontrado.")

def consultar_abertos(banco):
    return banco.execute("""
        SELECT em.id, eq.codigo, eq.nome, s.nome AS solicitante, em.retirada
        FROM emprestimo em JOIN equipamento eq ON eq.id = em.equipamento_id
        JOIN solicitante s ON s.id = em.solicitante_id
        WHERE em.devolucao IS NULL ORDER BY em.id DESC
    """).fetchall()

ROTAS = {"/": "Empréstimos em aberto", "/equipamentos": "Equipamentos",
         "/solicitantes": "Solicitantes", "/emprestar": "Novo empréstimo"}

CSS = """
*{box-sizing:border-box}body{margin:0;background:#f5f6f8;color:#1b2940;
font:17px system-ui,sans-serif}header{background:#14233b;color:white;padding:25px 6%}
header strong{font-size:24px}nav{display:flex;flex-wrap:wrap;gap:10px;margin-top:18px}
nav a{color:white;padding:8px 12px;border-radius:6px}nav a[aria-current]{background:#385575}
main{max-width:1050px;margin:30px auto;padding:0 22px}section{background:white;border:1px solid
#dbe1e8;border-radius:9px;padding:23px;margin-bottom:18px}h1{margin:0 0 20px;font-size:31px}
h2{margin:0 0 14px;font-size:20px}label{display:block;margin-bottom:13px}
input,select,button{font:inherit;padding:8px 12px;border-radius:5px}
input,select{display:block;width:100%;max-width:410px;border:1px solid #718096;margin-top:4px}
button{background:#194c63;color:white;border:0;cursor:pointer}a{color:#194c63}
table{border-collapse:collapse;width:100%}th,td{text-align:left;padding:9px;border-bottom:1px solid #e0e5ed}
.ok,.erro{padding:12px;border-radius:5px}.ok{background:#dbf2e6}.erro{background:#ffdedc}
"""

def escapar(valor):
    return html.escape(str(valor), quote=True)

def tabela(colunas, linhas, acoes=None):
    if not linhas:
        return "<p>Nenhum registro encontrado.</p>"
    cabecalho = "".join(f"<th scope='col'>{titulo}</th>" for _, titulo in colunas)
    corpo = []
    for linha in linhas:
        celulas = "".join(f"<td>{escapar(linha[chave])}</td>" for chave, _ in colunas)
        if acoes:
            celulas += f"<td>{acoes(linha)}</td>"
        corpo.append(f"<tr>{celulas}</tr>")
    if acoes:
        cabecalho += "<th scope='col'>Ação</th>"
    return f"<table><thead><tr>{cabecalho}</tr></thead><tbody>{''.join(corpo)}</tbody></table>"

def opcoes(linhas, exibir):
    return "".join(
        f"<option value='{linha['id']}'>{escapar(exibir(linha))}</option>" for linha in linhas
    )

def tela(banco, rota):
    if rota == "/equipamentos":
        linhas = banco.execute("SELECT * FROM equipamento ORDER BY codigo").fetchall()
        return ("""<section><h2>Cadastrar equipamento</h2><form method="post">
            <label>Código patrimonial<input name="codigo" maxlength="25"></label>
            <label>Nome do equipamento<input name="nome" maxlength="100"></label>
            <button>Salvar equipamento</button></form></section><section>
            <h2>Equipamentos cadastrados</h2>"""
            + tabela([("codigo", "Código"), ("nome", "Equipamento")], linhas) + "</section>")
    if rota == "/solicitantes":
        linhas = banco.execute("SELECT * FROM solicitante ORDER BY nome").fetchall()
        return ("""<section><h2>Cadastrar solicitante</h2><form method="post">
            <label>Nome completo<input name="nome" maxlength="100"></label>
            <button>Salvar solicitante</button></form></section><section>
            <h2>Solicitantes cadastrados</h2>""" + tabela([("nome", "Nome")], linhas) + "</section>")
    if rota == "/emprestar":
        equipamentos = banco.execute("SELECT * FROM equipamento ORDER BY codigo").fetchall()
        solicitantes = banco.execute("SELECT * FROM solicitante ORDER BY nome").fetchall()
        return f"""<section><form method="post">
            <label>Equipamento<select name="equipamento"><option value="">Selecione</option>
            {opcoes(equipamentos, lambda e: e['codigo'] + ' · ' + e['nome'])}</select></label>
            <label>Solicitante<select name="solicitante"><option value="">Selecione</option>
            {opcoes(solicitantes, lambda s: s['nome'])}</select></label>
            <button>Registrar empréstimo</button></form></section>"""
    return "<section><p>Equipamentos que ainda precisam ser devolvidos.</p>" + tabela(
        [("codigo", "Código"), ("nome", "Equipamento"), ("solicitante", "Solicitante"),
         ("retirada", "Retirada")],
        consultar_abertos(banco),
        lambda linha: f"""<form action="/devolver" method="post">
            <input type="hidden" name="id" value="{linha['id']}">
            <button>Registrar devolução</button></form>""",
    ) + "</section>"

def pagina(banco, rota, mensagem="", erro=False):
    links = []
    for caminho, nome in ROTAS.items():
        atual = ' aria-current="page"' if caminho == rota else ''
        links.append(f'<a href="{caminho}"{atual}>{nome}</a>')
    classe = "erro" if erro else "ok"
    aviso = f'<p class="{classe}" role="status">{escapar(mensagem)}</p>' if mensagem else ""
    return f"""<!doctype html><html lang="pt-BR"><meta charset="utf-8">
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <title>{ROTAS[rota]} | Controle de equipamentos</title><style>{CSS}</style>
        <header><strong>Controle de equipamentos</strong><nav>{''.join(links)}</nav></header>
        <main><h1>{ROTAS[rota]}</h1>{aviso}{tela(banco, rota)}</main></html>"""

MENSAGENS = {
    "/equipamentos": "Equipamento cadastrado com sucesso.",
    "/solicitantes": "Solicitante cadastrado com sucesso.",
    "/emprestar": "Empréstimo registrado com sucesso.",
    "/devolver": "Devolução registrada com sucesso.",
}

class Servidor(BaseHTTPRequestHandler):
    def enviar_pagina(self, banco, rota, mensagem="", erro=False):
        conteudo = pagina(banco, rota, mensagem, erro).encode("utf-8")
        self.send_response(422 if erro else 200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(conteudo)))
        self.end_headers()
        self.wfile.write(conteudo)

    def do_GET(self):
        url = urlsplit(self.path)
        if url.path not in ROTAS:
            self.send_error(404)
            return
        evento = parse_qs(url.query).get("evento", [""])[0]
        with closing(conectar(self.server.arquivo)) as banco:
            self.enviar_pagina(banco, url.path, MENSAGENS.get(evento, ""))

    def do_POST(self):
        rota = urlsplit(self.path).path
        if rota not in MENSAGENS:
            self.send_error(404)
            return
        tamanho = int(self.headers.get("Content-Length", 0))
        if tamanho > 4096:
            self.send_error(413)
            return
        campos = parse_qs(self.rfile.read(tamanho).decode("utf-8", errors="replace"))
        def campo(nome):
            return campos.get(nome, [""])[0].strip()

        destino = "/" if rota in {"/emprestar", "/devolver"} else rota
        with closing(conectar(self.server.arquivo)) as banco:
            try:
                with banco:
                    if rota == "/equipamentos":
                        cadastrar_equipamento(banco, campo("codigo"), campo("nome"))
                    elif rota == "/solicitantes":
                        nome = campo("nome")
                        if not nome:
                            raise ValueError("Preencha o nome do solicitante.")
                        banco.execute("INSERT INTO solicitante (nome) VALUES (?)", (nome,))
                    elif rota == "/emprestar":
                        registrar_emprestimo(banco, campo("equipamento"), campo("solicitante"))
                    else:
                        registrar_devolucao(banco, campo("id"))
            except ValueError as erro:
                self.enviar_pagina(banco, "/" if rota == "/devolver" else rota, str(erro), True)
                return
        self.send_response(303)
        self.send_header("Location", destino + "?" + urlencode({"evento": rota}))
        self.end_headers()

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--db", type=Path, default=Path(__file__).with_name("equipamentos.sqlite3"))
    args = parser.parse_args()
    with closing(conectar(args.db)) as banco:
        banco.executescript(SCHEMA)
    with ThreadingHTTPServer(("127.0.0.1", args.port), Servidor) as servidor:
        servidor.arquivo = args.db
        print(f"Abra http://127.0.0.1:{args.port}", flush=True)
        servidor.serve_forever()

if __name__ == "__main__":
    main()
