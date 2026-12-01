import argparse
import json
import os
import signal
import sys
import time
from datetime import datetime
from typing import Any

from criar_fila import (
    DEFAULT_QUEUE_NAME,
    configurar_saida_utf8,
    criar_cliente_sqs,
    resolver_queue_url,
)


def processar_pedido(body: str) -> tuple[str, str]:
    payload = json.loads(body)
    if not isinstance(payload, dict):
        raise ValueError("Payload JSON deve ser um objeto.")

    req_id = payload.get("requisicaoId")
    if not isinstance(req_id, str) or not req_id.strip():
        raise ValueError("Campo 'requisicaoId' ausente ou invalido.")

    hospital_raw = payload.get("hospital")
    hospital = hospital_raw.strip() if isinstance(hospital_raw, str) and hospital_raw.strip() else "Desconhecido"
    guia = f"G-{req_id.strip()}"
    return guia, hospital


def receber_mensagens(
    sqs: Any,
    queue_url: str,
    wait_time_seconds: int = 5,
    max_number_of_messages: int = 1,
) -> list[dict[str, Any]]:
    resp = sqs.receive_message(
        QueueUrl=queue_url,
        MaxNumberOfMessages=max_number_of_messages,
        WaitTimeSeconds=wait_time_seconds,
        MessageSystemAttributeNames=["ApproximateReceiveCount"],
    )
    return resp.get("Messages", [])


def consumir_uma_iteracao(
    sqs: Any,
    queue_url: str,
    pid: int | None = None,
    wait_time_seconds: int = 5,
    processing_delay: float = 0.15,
) -> str:
    worker_pid = os.getpid() if pid is None else pid
    mensagens = receber_mensagens(
        sqs,
        queue_url=queue_url,
        wait_time_seconds=wait_time_seconds,
        max_number_of_messages=1,
    )
    if not mensagens:
        return "empty"

    msg = mensagens[0]
    msg_id = msg.get("MessageId", "?")
    attrs = msg.get("Attributes") or {}
    receive_count = attrs.get("ApproximateReceiveCount", "?")
    body = msg.get("Body", "")
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]

    try:
        guia, hospital = processar_pedido(body)
        if processing_delay > 0:
            time.sleep(processing_delay)
        print(
            f"[{ts}] [PID {worker_pid}] Guia gerada: {guia} | Hospital: {hospital} | "
            f"ApproximateReceiveCount={receive_count} | MessageId={msg_id}",
            flush=True,
        )
        sqs.delete_message(QueueUrl=queue_url, ReceiptHandle=msg["ReceiptHandle"])
        return "processed"
    except Exception as exc:
        print(
            f"[{ts}] [PID {worker_pid}] ERRO ao processar MessageId={msg_id} | "
            f"ApproximateReceiveCount={receive_count} | Motivo: {exc} | Body={body} | "
            f"Mensagem NAO apagada (retornara apos VisibilityTimeout)",
            flush=True,
        )
        return "failed"


def executar_loop(
    sqs: Any,
    queue_url: str,
    wait_time_seconds: int = 5,
    processing_delay: float = 0.15,
    max_seconds: float | None = None,
    max_empty_polls: int | None = None,
) -> dict[str, int]:
    pid = os.getpid()
    stop_requested = False

    def _handle_stop(signum: int, _frame: Any) -> None:
        nonlocal stop_requested
        stop_requested = True

    signal.signal(signal.SIGINT, _handle_stop)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, _handle_stop)

    ts_inicio = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
    print(
        f"[{ts_inicio}] [PID {pid}] Consumidor iniciado | QueueUrl={queue_url} | "
        f"WaitTimeSeconds={wait_time_seconds} | Delay={processing_delay}s",
        flush=True,
    )

    inicio = time.monotonic()
    processadas = 0
    falhas = 0
    vazios_consecutivos = 0

    try:
        while not stop_requested:
            if max_seconds is not None and (time.monotonic() - inicio) >= max_seconds:
                break

            resultado = consumir_uma_iteracao(
                sqs,
                queue_url=queue_url,
                pid=pid,
                wait_time_seconds=wait_time_seconds,
                processing_delay=processing_delay,
            )
            if resultado == "processed":
                processadas += 1
                vazios_consecutivos = 0
            elif resultado == "failed":
                falhas += 1
                vazios_consecutivos = 0
            else:
                vazios_consecutivos += 1
                if max_empty_polls is not None and vazios_consecutivos >= max_empty_polls:
                    break
    except KeyboardInterrupt:
        pass

    ts_fim = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
    print(
        f"[{ts_fim}] [PID {pid}] Consumidor encerrado | processadas={processadas} | falhas={falhas}",
        flush=True,
    )
    return {"processadas": processadas, "falhas": falhas}


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Consome pedidos da fila SQS 'guias', gera guias G-<requisicaoId> e trata falhas sem delete."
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
    parser.add_argument(
        "--wait-time",
        type=int,
        default=5,
        help="WaitTimeSeconds para long polling (padrao: 5).",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=0.15,
        help="Tempo simulado de processamento em segundos (padrao: 0.15).",
    )
    parser.add_argument(
        "--max-seconds",
        type=float,
        default=None,
        help="Tempo maximo de execucao em segundos (opcional; padrao: continuo).",
    )
    parser.add_argument(
        "--max-empty-polls",
        type=int,
        default=None,
        help="Encerra apos N polls vazios consecutivos (opcional; padrao: continuo).",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    configurar_saida_utf8()
    args = parse_args(argv)
    sqs = criar_cliente_sqs()
    queue_url = resolver_queue_url(sqs, queue_name=args.queue_name, queue_url=args.queue_url)
    executar_loop(
        sqs,
        queue_url=queue_url,
        wait_time_seconds=args.wait_time,
        processing_delay=args.delay,
        max_seconds=args.max_seconds,
        max_empty_polls=args.max_empty_polls,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
