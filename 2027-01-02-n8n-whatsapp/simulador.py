"""Faz o papel da Meta: envia mensagens assinadas ao n8n e recebe as respostas.
Uso: python simulador.py   (só biblioteca padrão)"""
import hashlib, hmac, json, os, sys, threading, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

N8N = os.getenv("N8N_URL", "http://n8n:5678/webhook/whatsapp")
SEGREDO = b"segredo-ficticio-do-app"
ANA, BETO, CAIO, DORA = "5551900000001", "555100000002", "5551900000003", "5551900000004"
EVA = "BR.usuario-ficticio"  # usa nome de usuário: a Meta não informa o telefone
RODADA = str(int(time.time()))
enviadas, tentativas, falhar = [], [], set()


class MetaFalsa(BaseHTTPRequestHandler):
    def do_POST(self):
        dados = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        destino = dados.get("to") or dados["recipient"]
        tentativas.append(destino)
        erro = destino in falhar or self.headers["Authorization"] != "Bearer token-ficticio"
        if not erro:
            enviadas.append(dados)
        corpo = b'{"messages":[{"id":"wamid.resposta"}]}'
        self.send_response(500 if erro else 200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)

    def log_message(self, *args):
        pass


def msg(de, texto=None, botao=None, tipo="text", ident=None, idade=0):
    m = {"from" if de.isdigit() else "from_user_id": de, "id": f"wamid.{RODADA}.{ident or time.time_ns()}",
         "timestamp": str(int(time.time()) - idade), "type": tipo}
    if botao:
        m.update(type="interactive", interactive={"type": "button_reply",
                 "button_reply": {"id": botao, "title": botao}})
    elif tipo == "text":
        m["text"] = {"body": texto}
    else:
        m[tipo] = {"id": "midia-ficticia"}
    return m


def postar(*mensagens, status=None, segredo=SEGREDO):
    valor = {"messaging_product": "whatsapp"}
    valor.update({"statuses": status} if status else {"messages": list(mensagens)})
    corpo = json.dumps({"object": "whatsapp_business_account",
        "entry": [{"id": "1", "changes": [{"field": "messages", "value": valor}]}]}).encode()
    assinatura = "sha256=" + hmac.new(segredo, corpo, hashlib.sha256).hexdigest()
    return http(urllib.request.Request(N8N, corpo, {
        "Content-Type": "application/json", "X-Hub-Signature-256": assinatura}))[0]


def http(pedido):
    try:
        with urllib.request.urlopen(pedido, timeout=15) as r:
            return r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, ""


def respostas(acao, esperadas, espera=8):
    """Roda a ação e devolve os textos enviados. Aguarda um pouco mais para flagrar excesso."""
    antes, limite = len(enviadas), time.time() + espera
    acao()
    while len(enviadas) - antes < esperadas and time.time() < limite:
        time.sleep(0.1)
    time.sleep(1.5)
    return [e.get("text", e.get("interactive", {}).get("body", {})).get("body")
            or e["interactive"]["body"]["text"] for e in enviadas[antes:]]


placar = []


def caso(nome, passou):
    placar.append(passou)
    print(f"{len(placar):02d} | {nome:<58} | {'passa' if passou else 'FALHA'}", flush=True)


def tem(lista, *trechos):
    return len(lista) == len(trechos) and all(t in r for t, r in zip(trechos, lista))


def main():
    servidor = ThreadingHTTPServer(("0.0.0.0", 8099), MetaFalsa)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()

    url = N8N + "?hub.mode=subscribe&hub.challenge=777&hub.verify_token="
    caso("Verificação com o token certo devolve o desafio",
         http(url + "aurora-token-de-verificacao") == (200, "777"))
    caso("Verificação com token errado é recusada", http(url + "errado")[0] == 403)

    codigo = []
    r = respostas(lambda: codigo.append(postar(msg(ANA, "oi"), segredo=b"outro")), 0)
    caso("Assinatura falsa: 401 e nenhuma resposta", codigo == [401] and r == [])

    r = respostas(lambda: postar(msg(ANA, "Olá", ident="A")), 1)
    caso("Saudação mostra o menu", tem(r, "Como posso ajudar?")
         and len(enviadas[-1]["interactive"]["action"]["buttons"]) == 3)
    caso("A mesma mensagem reenviada não gera resposta",
         respostas(lambda: postar(msg(ANA, "Olá", ident="A")), 0) == [])

    def dez_iguais():
        with ThreadPoolExecutor(10) as t:
            list(t.map(lambda _: postar(msg(ANA, "menu", ident="B")), range(10)))
    caso("Dez cópias ao mesmo tempo geram uma resposta", len(respostas(dez_iguais, 1)) == 1)

    caso("Avisos de entregue e lido são ignorados", respostas(lambda: postar(
         status=[{"id": "x", "status": "delivered"}, {"id": "x", "status": "read"}]), 0) == [])
    caso("Botão de pedido pergunta o número",
         tem(respostas(lambda: postar(msg(ANA, botao="pedido")), 1), "4 dígitos"))
    caso("Pedido 1042 pela dona do pedido",
         tem(respostas(lambda: postar(msg(ANA, "É o 1042")), 1), "em transporte"))
    caso("Pedido 1042 por outra pessoa não revela nada",
         tem(respostas(lambda: postar(msg(BETO, "1042")), 1), "Não encontrei"))
    caso("Pedido 1043 com telefone sem o nono dígito",
         tem(respostas(lambda: postar(msg(BETO, "pedido 1043")), 1), "em separação"))
    caso("Pergunta de horário", tem(respostas(
         lambda: postar(msg(BETO, "Qual o horário?")), 1), "das 8h às 18h"))
    caso("Áudio recebe aviso e menu",
         tem(respostas(lambda: postar(msg(BETO, tipo="audio")), 1), "áudio"))
    caso("Duas mensagens no mesmo envio, duas respostas", tem(respostas(
         lambda: postar(msg(BETO, "horário"), msg(BETO, "1043")), 2), "8h", "em separação"))
    caso("Duas mensagens sem sentido seguidas chamam uma pessoa",
         tem(respostas(lambda: postar(msg(CAIO, "xyz")), 1), "Não entendi")
         and tem(respostas(lambda: postar(msg(CAIO, "abc")), 1), "uma pessoa da equipe"))
    caso("Depois disso, o robô fica em silêncio",
         respostas(lambda: postar(msg(CAIO, "oi")), 0) == [])
    caso("Mensagem de dois dias atrás não é respondida",
         respostas(lambda: postar(msg(DORA, "oi", idade=172800)), 0) == [])
    caso("Quem usa nome de usuário recebe resposta",
         tem(respostas(lambda: postar(msg(EVA, "1042")), 1), "Não encontrei")
         and enviadas[-1].get("recipient") == EVA)
    falhar.add(DORA)
    r = respostas(lambda: postar(msg(DORA, "oi")), 0, 1)
    time.sleep(5)
    caso("Envio com falha é tentado 3 vezes", r == [] and tentativas.count(DORA) == 3)

    print(f"Resultado: {sum(placar)} de {len(placar)}")
    sys.exit(0 if all(placar) else 1)


main()
