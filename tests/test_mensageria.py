import json
import os
import sys
from pathlib import Path

import pytest
from botocore.exceptions import ClientError

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import consumidor  # noqa: E402
import criar_fila  # noqa: E402
import produtor  # noqa: E402


class FakeSQSClient:
    def __init__(self, existing_queues: dict[str, dict] | None = None) -> None:
        self.queues: dict[str, dict] = existing_queues or {}
        self.sent_messages: list[dict] = []
        self.received_calls: list[dict] = []
        self.deleted_messages: list[dict] = []
        self.purged_queues: list[str] = []
        self.queued_responses: list[dict] = []
        self.raise_on_create_existing: bool = False

    def create_queue(self, QueueName: str, Attributes: dict[str, str] | None = None) -> dict:
        if QueueName in self.queues and self.raise_on_create_existing:
            raise ClientError(
                {"Error": {"Code": "QueueAlreadyExists", "Message": "Exists"}},
                "CreateQueue",
            )
        url = f"http://localhost:9324/000000000000/{QueueName}"
        self.queues[QueueName] = {
            "url": url,
            "attributes": dict(Attributes or {}),
        }
        return {"QueueUrl": url}

    def get_queue_url(self, QueueName: str) -> dict:
        if QueueName not in self.queues:
            raise ClientError(
                {"Error": {"Code": "QueueDoesNotExist", "Message": "Missing"}},
                "GetQueueUrl",
            )
        return {"QueueUrl": self.queues[QueueName]["url"]}

    def set_queue_attributes(self, QueueUrl: str, Attributes: dict[str, str]) -> dict:
        for q in self.queues.values():
            if q["url"] == QueueUrl:
                q["attributes"].update(Attributes)
        return {}

    def get_queue_attributes(self, QueueUrl: str, AttributeNames: list[str] | None = None) -> dict:
        for q in self.queues.values():
            if q["url"] == QueueUrl:
                attrs = dict(q["attributes"])
                attrs.setdefault("ApproximateNumberOfMessages", "0")
                attrs.setdefault("ApproximateNumberOfMessagesNotVisible", "0")
                return {"Attributes": attrs}
        return {"Attributes": {}}

    def purge_queue(self, QueueUrl: str) -> dict:
        self.purged_queues.append(QueueUrl)
        return {}

    def send_message(self, QueueUrl: str, MessageBody: str) -> dict:
        idx = len(self.sent_messages) + 1
        msg_id = f"msg-{idx:03d}"
        self.sent_messages.append(
            {"QueueUrl": QueueUrl, "MessageBody": MessageBody, "MessageId": msg_id}
        )
        return {"MessageId": msg_id}

    def receive_message(self, **kwargs) -> dict:
        self.received_calls.append(kwargs)
        if self.queued_responses:
            return self.queued_responses.pop(0)
        return {}

    def delete_message(self, QueueUrl: str, ReceiptHandle: str) -> dict:
        self.deleted_messages.append(
            {"QueueUrl": QueueUrl, "ReceiptHandle": ReceiptHandle}
        )
        return {}


def test_gerar_pedidos_retorna_20_validos_e_1_invalido():
    pedidos = produtor.gerar_pedidos()
    assert len(pedidos) == 21
    validos = [p for p in pedidos if "requisicaoId" in p]
    invalidos = [p for p in pedidos if "requisicaoId" not in p]
    assert len(validos) == 20
    assert len(invalidos) == 1
    assert validos[0] == {"requisicaoId": "R-001", "hospital": "H-Recife"}
    assert validos[-1] == {"requisicaoId": "R-020", "hospital": "H-Recife"}
    assert invalidos[0]["hospital"] == "H-Recife"


def test_publicar_pedidos_envia_21_mensagens_json():
    fake = FakeSQSClient()
    url = "http://localhost:9324/000000000000/guias"
    resultados = produtor.publicar_pedidos(fake, url)
    assert len(resultados) == 21
    assert len(fake.sent_messages) == 21
    assert all(m["QueueUrl"] == url for m in fake.sent_messages)
    decodificados = [json.loads(m["MessageBody"]) for m in fake.sent_messages]
    assert [d.get("requisicaoId") for d in decodificados[:20]] == [
        f"R-{i:03d}" for i in range(1, 21)
    ]
    assert "requisicaoId" not in decodificados[20]


def test_processar_pedido_valido_e_invalidos():
    guia, hospital = consumidor.processar_pedido('{"requisicaoId": "R-001", "hospital": "H-Recife"}')
    assert guia == "G-R-001"
    assert hospital == "H-Recife"

    with pytest.raises(ValueError):
        consumidor.processar_pedido('{"hospital": "H-Recife"}')

    with pytest.raises(ValueError):
        consumidor.processar_pedido('{"requisicaoId": "   ", "hospital": "H-Recife"}')

    with pytest.raises(ValueError):
        consumidor.processar_pedido('["nao-eh-dict"]')

    with pytest.raises(json.JSONDecodeError):
        consumidor.processar_pedido("json-quebrado")


def test_consumir_uma_iteracao_sucesso_deleta_mensagem(capsys):
    fake = FakeSQSClient()
    url = "http://localhost:9324/000000000000/guias"
    fake.queued_responses.append(
        {
            "Messages": [
                {
                    "MessageId": "m-1",
                    "ReceiptHandle": "rh-1",
                    "Body": '{"requisicaoId": "R-007", "hospital": "H-Recife"}',
                    "Attributes": {"ApproximateReceiveCount": "1"},
                }
            ]
        }
    )

    resultado = consumidor.consumir_uma_iteracao(
        fake, url, pid=4321, wait_time_seconds=1, processing_delay=0.0
    )
    assert resultado == "processed"
    assert fake.deleted_messages == [{"QueueUrl": url, "ReceiptHandle": "rh-1"}]
    assert fake.received_calls[0]["MessageSystemAttributeNames"] == ["ApproximateReceiveCount"]
    saida = capsys.readouterr().out
    assert "[PID 4321]" in saida
    assert "G-R-007" in saida
    assert "H-Recife" in saida
    assert "ApproximateReceiveCount=1" in saida


def test_consumir_uma_iteracao_erro_nao_deleta_e_loga_receive_count(capsys):
    fake = FakeSQSClient()
    url = "http://localhost:9324/000000000000/guias"
    fake.queued_responses.append(
        {
            "Messages": [
                {
                    "MessageId": "m-bad",
                    "ReceiptHandle": "rh-bad",
                    "Body": '{"hospital": "H-Recife"}',
                    "Attributes": {"ApproximateReceiveCount": "3"},
                }
            ]
        }
    )

    resultado = consumidor.consumir_uma_iteracao(
        fake, url, pid=9876, wait_time_seconds=1, processing_delay=0.0
    )
    assert resultado == "failed"
    assert fake.deleted_messages == []
    saida = capsys.readouterr().out
    assert "[PID 9876]" in saida
    assert "ERRO" in saida
    assert "ApproximateReceiveCount=3" in saida


def test_consumir_uma_iteracao_fila_vazia():
    fake = FakeSQSClient()
    url = "http://localhost:9324/000000000000/guias"
    resultado = consumidor.consumir_uma_iteracao(
        fake, url, pid=1111, wait_time_seconds=1, processing_delay=0.0
    )
    assert resultado == "empty"
    assert fake.deleted_messages == []


def test_garantir_fila_define_visibility_timeout_15():
    fake = FakeSQSClient()
    url, attrs = criar_fila.garantir_fila(fake, queue_name="guias", visibility_timeout="15")
    assert url == "http://localhost:9324/000000000000/guias"
    assert attrs["VisibilityTimeout"] == "15"

    fake.raise_on_create_existing = True
    fake.queues["guias"]["attributes"]["VisibilityTimeout"] = "30"
    url2, attrs2 = criar_fila.garantir_fila(fake, queue_name="guias", visibility_timeout="15")
    assert url2 == url
    assert attrs2["VisibilityTimeout"] == "15"


def test_resolver_queue_url_prioridade(monkeypatch):
    fake = FakeSQSClient(
        existing_queues={
            "guias": {
                "url": "http://localhost:9324/000000000000/guias",
                "attributes": {"VisibilityTimeout": "15"},
            }
        }
    )
    monkeypatch.delenv("QUEUE_URL", raising=False)
    assert criar_fila.resolver_queue_url(fake, "guias") == "http://localhost:9324/000000000000/guias"

    monkeypatch.setenv("QUEUE_URL", "http://localhost:9324/000000000000/env-guias")
    assert criar_fila.resolver_queue_url(fake, "guias") == "http://localhost:9324/000000000000/env-guias"
    assert (
        criar_fila.resolver_queue_url(fake, "guias", queue_url="http://explicit/guias")
        == "http://explicit/guias"
    )
