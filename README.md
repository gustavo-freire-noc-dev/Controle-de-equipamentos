# Controle de Empréstimo de Equipamentos

Protótipo local para registrar empréstimos de equipamentos compartilhados.

## Executar

1. Extraia o ZIP para uma pasta.
2. Instale o Python 3.10 ou superior, se necessário.
3. Abra o terminal nessa pasta e execute `py app.py` no Windows ou `python3 app.py` no Linux ou macOS.
4. Acesse http://127.0.0.1:8000 no navegador.

O SQLite acompanha o Python. O arquivo `equipamentos.sqlite3` é criado na primeira execução. Para encerrar, pressione Ctrl+C no terminal. Use `--port 8080` se a porta padrão estiver ocupada. Use `--db teste.sqlite3` para usar um banco de teste separado.

## Experimentar

Cadastre um equipamento com código CAL-01 e nome Calculadora científica. Cadastre um solicitante de exemplo. Abra Novo empréstimo e registre a retirada para o solicitante. A lista de empréstimos em aberto permite conferir a retirada e registrar a devolução.

Para testar o bloqueio, tente repetir o cadastro com o mesmo código ou registrar nova retirada antes de devolver o mesmo equipamento. O banco mantém o histórico de devoluções.

## Git

Se o pacote incluir `historico.bundle`, recupere o repositório local com `git clone historico.bundle equipamentos`. Publique o repositório na sua conta, se a instituição solicitar o link.
