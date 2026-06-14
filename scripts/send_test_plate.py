"""Script auxiliar de desenvolvimento: simula o webhook da câmera Intelbras
enviando placas fictícias para o servidor local, útil para testar o dashboard
sem depender do hardware. Não faz parte do pacote `src/lpr_webhook/` de
propósito — é uma ferramenta de linha de comando independente, não algo que
o servidor importa ou executa; roda separadamente, com o servidor já de pé
em outro terminal (`python main.py`)."""

import os
from datetime import datetime

import requests
from dotenv import load_dotenv

# Fica em scripts/, então sobe dois níveis (scripts/ -> raiz do projeto)
# para achar o .env — diferente de main.py, que já está na raiz.
_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(_PROJECT_ROOT, ".env"))


def _get_webhook_port():
    """Lê e valida WEBHOOK_PORT do mesmo `.env` que o servidor usa, para que
    o script sempre mire a porta certa sem precisar de um argumento de linha
    de comando."""
    value = os.getenv("WEBHOOK_PORT", "").strip()
    if not value:
        raise ValueError("WEBHOOK_PORT não definido no .env")

    try:
        port = int(value)
    except ValueError as exc:
        raise ValueError(f"WEBHOOK_PORT inválido: {value}") from exc

    if port < 1 or port > 65535:
        raise ValueError(f"WEBHOOK_PORT inválido: {value}")

    return port


def _get_webhook_host():
    host = os.getenv("WEBHOOK_HOST", "127.0.0.1").strip()
    return host or "127.0.0.1"


def send_fake_plate(plate_number, vehicle_color="Black", plate_color="White"):
    """Monta um payload no formato exato do `TollgateInfo` real (mesmos
    campos que a câmera manda) e faz um POST para o webhook local. Serve
    tanto para popular o dashboard com dados de teste quanto para validar
    manualmente que `save_plate_reading` está processando o payload como
    esperado, sem precisar da câmera física."""
    try:
        port = _get_webhook_port()
    except ValueError as error:
        print(f"Erro de configuração: {error}")
        return False

    host = _get_webhook_host()
    url = f"http://{host}:{port}/NotificationInfo/TollgateInfo"

    payload = {
        "Picture": {
            "Plate": {
                "PlateNumber": plate_number.upper(),
                "PlateColor": plate_color,
                "Confidence": 95,
                "IsExist": True,
            },
            "Vehicle": {
                "VehicleColor": vehicle_color,
                "VehicleSeries": "Test",
                "VehicleSign": "TestBrand",
                "VehicleType": "Car",
            },
            "SnapInfo": {
                "AccurateTime": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "DeviceID": "TestDevice",
                "Direction": "Obverse",
                "SnapTime": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "TriggerSource": "Video",
            },
        }
    }

    try:
        response = requests.post(url, json=payload, timeout=10)
        print(f"Placa {plate_number} enviada com sucesso.")
        print(f"Status: {response.status_code}")
        print(f"Resposta: {response.json()}")
        return True
    except Exception as error:
        print(f"Erro ao enviar placa {plate_number}: {error}")
        return False


if __name__ == "__main__":
    test_plates = [
        "ABC1234",
        "BCD2345",
        "CDE3456",
        "DEF4567",
        "EFG5678",
    ]

    print("Enviando placas de teste...")
    for plate in test_plates:
        send_fake_plate(plate)
        print("-" * 40)

    custom_plate = input("Digite uma placa personalizada (ou Enter para sair): ").strip()
    if custom_plate:
        send_fake_plate(custom_plate)
