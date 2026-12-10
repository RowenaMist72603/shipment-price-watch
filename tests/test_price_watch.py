from src.price_watch import ShipmentEvent, ShipmentOffer, decide_price


def test_large_shipment_price_change_enters_review():
    offer = ShipmentOffer("northline", "A-B", 100.0, 118.0, ShipmentEvent("trk-1", "delivered", "2026-10-25T08:00:00Z"))

    decision = decide_price(offer, band=0.10)

    assert decision.action == "review"
    assert decision.change_ratio == 0.18
