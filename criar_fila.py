import argparse
import os
import sys
from typing import Any

import boto3
from botocore.exceptions import ClientError

DEFAULT_ENDPOINT_URL = os.getenv("SQS_ENDPOINT_URL", "http://localhost:9324")
DEFAULT_REGION = os.getenv("AWS_DEFAULT_REGION", "us-east-1")
DEFAULT_ACCESS_KEY = os.getenv("AWS_ACCESS_KEY_ID", "x")
DEFAULT_SECRET_KEY = os.getenv("AWS_SECRET_ACCESS_KEY", "x")
DEFAULT_QUEUE_NAME = os.getenv("QUEUE_NAME", "guias")
DEFAULT_VISIBILITY_TIMEOUT = os.getenv("VISIBILITY_TIMEOUT", "15")


def configurar_saida_utf8() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", line_buffering=True)


def criar_cliente_sqs(
    endpoint_url: str | None = None,
    region_name: str | None = None,
    aws_access_key_id: str | None = None,
    aws_secret_access_key: str | None = None,
) -> Any:
    endpoint = os.getenv("SQS_ENDPOINT_URL", DEFAULT_ENDPOINT_URL) if endpoint_url is None else endpoint_url
    region = os.getenv("AWS_DEFAULT_REGION", DEFAULT_REGION) if region_name is None else region_name
    access_key = os.getenv("AWS_ACCESS_KEY_ID", DEFAULT_ACCESS_KEY) if aws_access_key_id is None else aws_access_key_id
    secret_key = os.getenv("AWS_SECRET_ACCESS_KEY", DEFAULT_SECRET_KEY) if aws_secret_access_key is None else aws_secret_access_key

    kwargs: dict[str, Any] = {
        "region_name": region,
        "aws_access_key_id": access_key,
        "aws_secret_access_key": secret_key,
    }
    if endpoint:
        kwargs["endpoint_url"] = endpoint

    return boto3.client("sqs", **kwargs)


def resolver_queue_url(
    sqs: Any,
    queue_name: str = DEFAULT_QUEUE_NAME,
    queue_url: str | None = None,
) -> str:
    if queue_url:
        return queue_url
    env_url = os.getenv("QUEUE_URL")
    if env_url:
        return env_url
    response = sqs.get_queue_url(QueueName=queue_name)
    return response["QueueUrl"]


def garantir_fila(
    sqs: Any,
    queue_name: str = DEFAULT_QUEUE_NAME,
    visibility_timeout: str | int = DEFAULT_VISIBILITY_TIMEOUT,
) -> tuple[str, dict[str, str]]:
    vt_str = str(visibility_timeout)
    try:
        resp = sqs.create_queue(
            QueueName=queue_name,
            Attributes={"VisibilityTimeout": vt_str},
        )
        queue_url = resp["QueueUrl"]
    except ClientError as exc:
        code = exc.response.get("Error", {}).get("Code", "")
        if code in {"QueueAlreadyExists", "QueueNameExists"}:
            queue_url = sqs.get_queue_url(QueueName=queue_name)["QueueUrl"]
        else:
            raise

    sqs.set_queue_attributes(
        QueueUrl=queue_url,
        Attributes={"VisibilityTimeout": vt_str},
    )
    attrs = sqs.get_queue_attributes(
        QueueUrl=queue_url,
        AttributeNames=["All"],
    ).get("Attributes", {})
    return queue_url, attrs


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Cria/garante a fila SQS 'guias' no ElasticMQ com VisibilityTimeout=15."
    )
    parser.add_argument(
        "--queue-name",
        default=DEFAULT_QUEUE_NAME,
        help=f"Nome da fila SQS (padrao: {DEFAULT_QUEUE_NAME}).",
    )
    parser.add_argument(
        "--visibility-timeout",
        default=DEFAULT_VISIBILITY_TIMEOUT,
        help=f"VisibilityTimeout em segundos (padrao: {DEFAULT_VISIBILITY_TIMEOUT}).",
    )
    parser.add_argument(
        "--purge",
        action="store_true",
        help="Limpa todas as mensagens da fila apos garantir sua existencia.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    configurar_saida_utf8()
    args = parse_args(argv)
    sqs = criar_cliente_sqs()
    queue_url, attrs = garantir_fila(
        sqs,
        queue_name=args.queue_name,
        visibility_timeout=args.visibility_timeout,
    )

    if args.purge:
        sqs.purge_queue(QueueUrl=queue_url)
        attrs = sqs.get_queue_attributes(
            QueueUrl=queue_url,
            AttributeNames=["All"],
        ).get("Attributes", {})
        print(f"Fila '{args.queue_name}' limpa via purge_queue.", flush=True)

    print(f"QueueUrl: {queue_url}", flush=True)
    print(f"VisibilityTimeout: {attrs.get('VisibilityTimeout', '?')}", flush=True)
    print(f"ApproximateNumberOfMessages: {attrs.get('ApproximateNumberOfMessages', '?')}", flush=True)
    print(
        f"ApproximateNumberOfMessagesNotVisible: {attrs.get('ApproximateNumberOfMessagesNotVisible', '?')}",
        flush=True,
    )
    print(f'PowerShell: $env:QUEUE_URL="{queue_url}"', flush=True)
    print(f'Bash:       export QUEUE_URL="{queue_url}"', flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
