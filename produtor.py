import argparse
import json
import sys
from datetime import datetime
from typing import Any

from criar_fila import (
    DEFAULT_QUEUE_NAME,
    configurar_saida_utf8,
    criar_cliente_sqs,
    resolver_queue_url,
)


def gerar_pedidos(quantidade_validos: int = 20, hospital: str = "H-Recife") -> list[dict[str, Any]]:
    pedidos: list[dict[str, Any]] = [
        {"requisicaoId": f"R-{i:03d}", "hospital": hospital}
        for i in range(1, quantidade_validos + 1)
    ]
    pedidos.append(
        {
            "hospital": hospital,
            "observacao": "pedido invalido sem requisicaoId",
        }
    )
    return pedidos


def publicar_pedidos(
    sqs: Any,
    queue_url: str,
    pedidos: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    lista = gerar_pedidos() if pedidos is None else pedidos
    total = len(lista)
    resultados: list[dict[str, Any]] = []
    validos = 0
    invalidos = 0

    for indice, pedido in enumerate(lista, start=1):
        corpo = json.dumps(pedido, ensure_ascii=False)
        resp = sqs.send_message(QueueUrl=queue_url, MessageBody=corpo)
        msg_id = resp.get("MessageId", "?")
        eh_valido = isinstance(pedido.get("requisicaoId"), str) and bool(pedido["requisicaoId"].strip())
        if eh_valido:
            validos += 1
            tipo = "VALIDO"
        else:
            invalidos += 1
            tipo = "INVALIDO"

        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
        print(
            f"[{ts}] [{indice:02d}/{total:02d}] [{tipo}] Enviado MessageId={msg_id} | Body={corpo}",
            flush=True,
        )
        resultados.append(
            {
                "indice": indice,
                "valido": eh_valido,
                "payload": pedido,
                "MessageId": msg_id,
            }
        )

    print(
        f"Resumo produtor: {total} mensagens enviadas ({validos} validas, {invalidos} invalidas) para {queue_url}",
        flush=True,
    )
    return resultados


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Publica 20 pedidos validos e 1 invalido na fila SQS 'guias'."
    )
    parser.add_argument(
        "--queue-url",
        default=None,
        help="URL explicita da fila SQS (opcional; sobrescreve QUEUE_URL/get_queue_url).",
    )
    parser.add_argument(
        "--queue-name",
        default=DEFAULT_QUEUE_NAME,
        help=f"Nome da fila SQS (padrao: {DEFAULT_QUEUE_NAME}).",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    configurar_saida_utf8()
    args = parse_args(argv)
    sqs = criar_cliente_sqs()
    queue_url = resolver_queue_url(sqs, queue_name=args.queue_name, queue_url=args.queue_url)
    publicar_pedidos(sqs, queue_url)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
