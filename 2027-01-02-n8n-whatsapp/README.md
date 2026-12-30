# Atendimento no WhatsApp com n8n

Fluxo de atendimento da loja fictícia Aurora: menu, consulta de pedido, horário e passagem para uma pessoa. Roda com um simulador no lugar da Meta, sem conta no WhatsApp Business.

![Fluxo no n8n](fluxo-n8n-atendimento.png)

## Como rodar

Você precisa do Docker. Nesta pasta:

```bash
docker compose up -d
```

Abra `http://localhost:5678`, crie a conta local e importe os arquivos:

```bash
docker compose exec n8n n8n import:credentials --input=/aurora/credenciais-ficticias.json
docker compose exec n8n n8n import:workflow --input=/aurora/1-preparar-tabelas.json
docker compose exec n8n n8n import:workflow --input=/aurora/2-atendimento.json
```

No n8n, abra "Aurora 1: preparar tabelas" e clique em Execute. Depois abra "Aurora 2: atendimento no WhatsApp" e clique em Publish. Então rode os 19 casos:

```bash
docker compose --profile teste run --rm --name simulador simulador
```

O resultado esperado é `Resultado: 19 de 19`.

## Arquivos

| Arquivo | Para que serve |
|---|---|
| `compose.yaml` | n8n 2.49.9 e o simulador |
| `credenciais-ficticias.json` | Chave e token inventados, só para o teste |
| `1-preparar-tabelas.json` | Cria as tabelas e dois pedidos fictícios |
| `2-atendimento.json` | O fluxo de atendimento |
| `simulador.py` | Faz o papel da Meta e confere as respostas |

Telefones, pedidos, chave e token são fictícios. Troque as credenciais e o token de verificação antes de ligar em um número real.
