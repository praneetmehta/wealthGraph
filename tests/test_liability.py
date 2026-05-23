import pytest

from app.modules.liability import LiabilityModule


@pytest.mark.asyncio
async def test_liability_calculate_value():
    module = LiabilityModule()
    assert module.asset_type == "liability"

    result = await module.calculate_value({"name": "Debt", "amount": 5000.0})
    assert result == -5000.0

    result = await module.calculate_value({"name": "Debt", "amount": -3000.0})
    assert result == -3000.0

    result = await module.calculate_value({"name": "Debt"})
    assert result == 0.0
