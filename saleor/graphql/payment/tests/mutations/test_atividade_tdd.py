import graphene
import pytest
from saleor.payment import TransactionEventType
from saleor.payment.models import TransactionEvent
from saleor.graphql.tests.utils import get_graphql_content
from saleor.checkout.models import Checkout

# A Query GraphQL que vamos testar (Usa TOKEN para evitar erro de node resolve)
TRANSACTION_PROCESS_MUTATION = """
    mutation TransactionProcess($token: UUID, $data: JSON) {
      transactionProcess(token: $token, data: $data) {
        transaction {
          id
        }
        errors {
          field
          message
          code
        }
      }
    }
"""


# ---------------------------------------------------
# CICLO 1: Teste do App Identifier
# ---------------------------------------------------
def test_transaction_process_fails_with_detailed_message_for_missing_app(
    app_api_client,
    transaction_item,
    checkout,
    permission_manage_payments,
    permission_manage_orders,
    permission_manage_checkouts,
):
    # Arrange (Preparação)
    transaction_item.checkout = checkout
    transaction_item.app_identifier = "app.inexistente.123"
    transaction_item.save()

    # IMPORTANTE: Criamos um evento de inicialização para satisfazer
    # a primeira validação e permitir que o código chegue no teste do App
    TransactionEvent.objects.create(
        transaction=transaction_item, type=TransactionEventType.AUTHORIZATION_REQUEST
    )

    # Damos permissões ao App
    app_api_client.app.permissions.add(permission_manage_payments)
    app_api_client.app.permissions.add(permission_manage_orders)
    app_api_client.app.permissions.add(permission_manage_checkouts)

    variables = {"token": transaction_item.token}

    # Act (Ação)
    response = app_api_client.post_graphql(TRANSACTION_PROCESS_MUTATION, variables)

    # Assert (Verificação)
    content = get_graphql_content(response)

    assert "errors" in content["data"]["transactionProcess"]
    error_message = content["data"]["transactionProcess"]["errors"][0]["message"]

    # Verifica se o ID do app está na mensagem de erro
    assert "app.inexistente.123" in error_message
    assert "Payment app with identifier" in error_message


# ---------------------------------------------------
# CICLO 2: Teste da Lista de Eventos
# ---------------------------------------------------
def test_transaction_process_shows_found_events_when_missing_init(
    app_api_client,
    transaction_item,
    checkout,
    permission_manage_payments,
    permission_manage_orders,
    permission_manage_checkouts,
):
    # Arrange
    transaction_item.checkout = checkout
    transaction_item.save()

    # Criamos um evento qualquer (CHARGE_SUCCESS) para ver se ele aparece na lista de erro
    TransactionEvent.objects.create(
        transaction=transaction_item, type=TransactionEventType.CHARGE_SUCCESS
    )

    app_api_client.app.permissions.add(permission_manage_payments)
    app_api_client.app.permissions.add(permission_manage_orders)
    app_api_client.app.permissions.add(permission_manage_checkouts)

    variables = {"token": transaction_item.token}

    # Act
    response = app_api_client.post_graphql(TRANSACTION_PROCESS_MUTATION, variables)

    # Assert
    content = get_graphql_content(response)
    message = content["data"]["transactionProcess"]["errors"][0]["message"]

    # Validação da mensagem (usa minúsculo pois é como salva no banco)
    assert "Found events:" in message
    assert "charge_success" in message
