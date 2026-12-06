# AgendaFlow 3.1

**Seu tempo, em perfeita sintonia.**

Projeto demonstrativo para agendamento online e gestão de estabelecimentos de beleza. Desenvolvido com Python e Flask, reúne a experiência de reserva do cliente e a administração de serviços em uma única aplicação.

## Funcionalidades

| Área | Recursos |
| --- | --- |
| Cliente | Reserva em quatro etapas, fotos ilustrativas, horários disponíveis, protocolo e consulta/cancelamento por código privado |
| Administração | Dashboard, calendário mensal, filtros por profissional, serviço e status, agendamento manual, reagendamento e atualização de status |
| Cadastros | Serviços, profissionais, especialidades, pesquisa e histórico de clientes |
| Disponibilidade | Expediente, bloqueios por data e prevenção de conflitos |
| Relatórios | Receita prevista e realizada, serviços mais procurados, atendimentos por profissional, cancelamentos, ocupação estimada e exportação diária Excel/PDF |

## Tecnologias

Python 3.9+, Flask, SQLite, HTML5, CSS3, JavaScript, Openpyxl, ReportLab, Waitress e Pytest.

## Instalação e execução

```bash
git clone https://github.com/gabriellycristine1/AgendaFlow3.1.git
cd AgendaFlow3.1/agendaflow31
python -m venv .venv
```

Ative o ambiente virtual (Windows CMD: `.venv\Scripts\activate.bat`; Linux/macOS: `source .venv/bin/activate`).

```bash
python -m pip install -r requirements.txt
python app.py
```

Acesse http://127.0.0.1:5000. A área administrativa está em `/admin`. Em um banco novo, a senha local de demonstração é `AgendaDemo123!`, salvo se `ADMIN_PASSWORD` tiver sido configurada antes da primeira execução. Não use essa senha em produção.

Para popular um banco sem reservas com dados fictícios, execute `python seed.py`. O script recusa bancos que já contêm reservas.

## Estrutura

```text
agendaflow31/
├── app.py             # Rotas, regras de negócio e persistência
├── seed.py            # Dados demonstrativos
├── requirements.txt
├── static/            # CSS, JavaScript e fotos WebP
├── templates/         # Interfaces Jinja
└── tests/             # Testes automatizados
```

## Testes

```bash
python -m pip install pytest
python -m pytest tests/test_agenda.py -v
```

Use `python -m pytest` para evitar que um pacote externo chamado `app` seja importado no lugar do módulo local. Os testes usam banco temporário. Na execução demonstrada pela autora, `test_pages` e `test_conflicts` passaram (2 testes, 1,45 s). Isso não equivale a cobertura integral ou auditoria de segurança.

## Regras de negócio e limitações

- Atendimento de segunda a sábado, com horários em intervalos de 30 minutos e antecedência máxima de 90 dias; a duração depende do serviço.
- O fuso horário é America/Manaus.
- Profissionais precisam estar vinculados aos serviços que realizam. Bloqueios são por data, não recorrentes.
- Clientes são agrupados por telefone. Receita realizada considera serviços concluídos, não confirmação de pagamento.
- Ocupação é estimada a partir do expediente atual e bloqueios; não representa histórico de escalas.
- Calendário mensal sem arrastar e soltar. Fotos são mapeadas por nome em `templates/photos.html`; novos cadastros sem mapeamento usam ícone padrão.

## Segurança e deploy

O código inclui hash de senha, proteção CSRF, cookies de sessão HttpOnly/SameSite e cabeçalhos de segurança. Para produção, configure `APP_ENV=production`, `SECRET_KEY` forte e persistente, `ADMIN_PASSWORD` exclusiva e `AGENDA_DB` em volume persistente. A senha inicial só é aplicada ao criar o banco; altere credenciais antigas antes de publicar. Use HTTPS via proxy e execute:

```bash
waitress-serve --listen=0.0.0.0:8000 app:app
```

Faça backup antes de migrar bancos existentes. Não versione `agenda.db`, ambientes virtuais, segredos ou dados pessoais. Códigos privados de reserva são credenciais. Antes de uso real, revise controles de acesso, proteção contra tentativas abusivas, backups e requisitos de privacidade/LGPD. O projeto é demonstrativo e não possui auditoria independente de segurança.

## Imagens e autoria

As fotografias são ilustrativas, fornecidas pela autora para demonstração; segundo a autora, os retratos foram obtidos de um gerador público de pessoas por IA. Não representam necessariamente profissionais reais. Verifique os termos de uso das imagens antes de redistribuir.

**Gabrielly Cristine — gabrielly.dev** · Projeto de portfólio.

[Repositório](https://github.com/gabriellycristine1/AgendaFlow3.1/tree/main/agendaflow31)
