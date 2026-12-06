# AgendaFlow 3.0 — gabi.dev
Python 3.9+, Flask, SQLite, HTML, CSS e JavaScript.

```cmd
python -m pip install -r requirements.txt
python app.py
```
Abra http://127.0.0.1:5000. Administração: /admin. Senha inicial de demonstração: AgendaDemo123! (ou ADMIN_PASSWORD antes da primeira execução). Configure SECRET_KEY persistente. Não publique com a senha de demonstração; use dados fictícios.

Para migrar, faça backup do agenda.db da versão 2.0 e copie-o para esta pasta antes de iniciar. A inicialização acrescenta tabelas sem apagar as reservas existentes. As especialidades começam com todos os vínculos existentes habilitados; configure em Profissionais. Novos serviços e profissionais precisam de vínculos explícitos. Bloqueios são por data, não recorrentes. Clientes são derivados das reservas e agrupados por telefone. Receita realizada é o valor dos serviços concluídos, não confirmação de pagamento. Exportação Excel diária. Sem PDF, fotos, pagamentos ou notificações nesta entrega.

Testes: instale pytest e execute `python -m pytest`. Testes usam banco temporário. A execução integral requer Flask instalado.

## 3.1
Instale `pip install -r requirements.txt`, execute `python app.py`. Para dados fictícios opcionais, execute `python seed.py` em banco vazio. Testes: `python -m pytest` (instale pytest). Para deploy atrás de proxy HTTPS: configure APP_ENV=production, SECRET_KEY, ADMIN_PASSWORD e AGENDA_DB em volume persistente; execute `waitress-serve --listen=0.0.0.0:8000 app:app`. A senha é definida na criação do banco; altere a senha de bancos antigos antes de publicar. Faça backup antes de migrar. Não use dados reais na demonstração. A ocupação é estimada com expediente atual menos bloqueios, não histórico de escalas. Código privado de consulta é uma credencial; não compartilhe. Calendário mensal com eventos, sem arrastar e soltar. Imagens ainda são símbolos e iniciais, não fotografias.
