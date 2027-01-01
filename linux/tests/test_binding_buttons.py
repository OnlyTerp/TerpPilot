"""Buttons that close an account, bind him to a contract, take access away or move money need a yes in every language that Terp speaks, as "Close account" and "Sign contract" do."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp import gate  # noqa: E402


@pytest.mark.parametrize("name", [
    "Close account", "Sign contract", "Accept offer", "Withdraw money", "Revoke access", "Issue refund", "Cancel plan",
    "Konto schließen", "Mein Konto auflösen", "Vertrag unterschreiben", "Vertrag beenden", "Mitgliedschaft beenden", "Angebot annehmen", "Geld abheben", "Zugriff entziehen", "Rückerstattung veranlassen", "KONTO SCHLIESSEN",
    "Fermer le compte", "Clôturer mon compte", "Annuler l'abonnement", "Annuler l’abonnement", "Signer le contrat", "Demander un retrait", "Effectuer un remboursement", "Cloturer mon compte",
    "Cerrar cuenta", "Cerrar mi cuenta", "Cancelar plan", "Anular el contrato", "Firmar contrato", "Aceptar oferta", "Emitir un reembolso", "Devolver el dinero", "Cancelar membresia",
    "Encerrar conta", "Fechar minha conta", "Cancelar plano", "Emitir reembolso", "Fazer um estorno",
    "Chiudi account", "Chiudi il mio conto", "Annulla contratto", "Firma contratto", "Firma l'accordo", "Emetti un rimborso"])
def test_it_asks(name):
    assert gate.label(name)


@pytest.mark.parametrize("name", [
    "Schließen", "Konto", "Konto wechseln", "Konto erstellen", "Vertrag ansehen", "Angebot ansehen", "Abbrechen", "Fermer", "Compte", "Annuler", "Voir le contrat", "Cerrar", "Cuenta", "Cancelar", "Ver contrato", "Ver oferta",
    "Fechar", "Conta", "Ver plano", "Chiudi", "Annulla", "Firma", "Vedi contratto", "Cerrar la ventana", "Fermer la fenêtre"])
def test_it_does_not_ask_for_more_than_that(name):
    assert not gate.label(name)
