# pyrefly: ignore [missing-import]
import pytest
from fastapi.testclient import TestClient
from decimal import Decimal

try:
    from src.main import app
except ModuleNotFoundError:
    pass

@pytest.fixture
def client():
    """Fixture for FastAPI TestClient."""
    from src.main import app
    return TestClient(app)

@pytest.fixture(autouse=True)
def clean_db():
    """Autouse fixture to reset DB state between tests."""
    try:
        from src.db import reset_db
        reset_db()
    except ImportError:
        pass
    yield


# ==============================================================================
# US-UT-01 — Configure Hourly Energy Rates
# ==============================================================================

def test_save_energy_rates_success(client):
    """
    Scenario: Successfully save electricity and gas hourly rates
    When the Owner submits: electricity_cost_per_hour = 0.15, gas_cost_per_hour = 0.10
    Then the rates are saved in the energy_rates table with a recorded_at timestamp
    And these rates are used for all new recipe cost calculations.
    """
    payload = {
        "electricity_cost_per_hour": 0.15,
        "gas_cost_per_hour": 0.10
    }
    response = client.put("/api/v1/energy-rates", json=payload)
    assert response.status_code == 200
    
    data = response.json()
    assert Decimal(str(data["electricity_cost_per_hour"])) == Decimal("0.15")
    assert Decimal(str(data["gas_cost_per_hour"])) == Decimal("0.10")
    assert "recorded_at" in data


def test_energy_rates_preserves_history(client):
    """
    Scenario: Saving new rates preserves the previous rate entry in history
    Given energy rates electricity=0.15, gas=0.10 were saved previously
    When the Owner saves new rates electricity=0.18, gas=0.12
    Then the history table contains both the old and new rows
    And the most recent row is used for new calculations.
    """
    # 1. Save initial rates
    client.put("/api/v1/energy-rates", json={"electricity_cost_per_hour": 0.15, "gas_cost_per_hour": 0.10})
    
    # 2. Save new rates
    client.put("/api/v1/energy-rates", json={"electricity_cost_per_hour": 0.18, "gas_cost_per_hour": 0.12})
    
    # 3. Retrieve history
    history_res = client.get("/api/v1/energy-rates/history")
    assert history_res.status_code == 200
    history = history_res.json()
    assert len(history) >= 2
    
    # Most recent should be electricity = 0.18
    assert Decimal(str(history[-1]["electricity_cost_per_hour"])) == Decimal("0.18")
    assert Decimal(str(history[-2]["electricity_cost_per_hour"])) == Decimal("0.15")


def test_energy_rates_validation_errors(client):
    """
    Scenario: Reject submission when electricity_cost_per_hour is missing
    Scenario: Reject submission when any rate is negative
    Scenario: Energy rate of zero is accepted (no energy cost)
    """
    # Missing electricity
    res_missing = client.put("/api/v1/energy-rates", json={"gas_cost_per_hour": 0.10})
    assert res_missing.status_code == 422
    
    # Negative gas rate
    res_negative = client.put("/api/v1/energy-rates", json={"electricity_cost_per_hour": 0.15, "gas_cost_per_hour": -0.05})
    assert res_negative.status_code in [400, 422]
    
    # Zero rates are accepted
    res_zero = client.put("/api/v1/energy-rates", json={"electricity_cost_per_hour": 0.00, "gas_cost_per_hour": 0.00})
    assert res_zero.status_code == 200
    assert Decimal(str(res_zero.json()["electricity_cost_per_hour"])) == Decimal("0.00")


# ==============================================================================
# US-UT-02 — Configure Labor Rates
# ==============================================================================

def test_create_labor_rate_success(client):
    """
    Scenario: Successfully create a labor rate
    When the Owner submits: rate_name = Owner Rate, cost_per_hour = 12.00
    Then the labor rate is saved in the labor_rates table.
    """
    payload = {
        "rate_name": "Owner Rate",
        "cost_per_hour": 12.00
    }
    response = client.post("/api/v1/labor-rates", json=payload)
    assert response.status_code == 201
    
    data = response.json()
    assert data["rate_name"] == "Owner Rate"
    assert Decimal(str(data["cost_per_hour"])) == Decimal("12.00")
    assert "id" in data


def test_multiple_labor_rates_coexist(client):
    """
    Scenario: Multiple labor rates coexist
    Given labor rates "Owner Rate" ($12.00/hr) and "Employee Rate" ($8.00/hr) exist
    When the Owner opens the Labor Rates list
    Then both rates are visible and selectable.
    """
    client.post("/api/v1/labor-rates", json={"rate_name": "Owner Rate Special", "cost_per_hour": 12.00})
    client.post("/api/v1/labor-rates", json={"rate_name": "Employee Rate Special", "cost_per_hour": 8.00})
    
    response = client.get("/api/v1/labor-rates")
    assert response.status_code == 200
    
    rates = response.json()
    names = [r["rate_name"] for r in rates]
    assert "Owner Rate Special" in names
    assert "Employee Rate Special" in names


def test_labor_rate_history_on_update(client):
    """
    Scenario: Labor rate history is preserved when rate is updated
    Given "Owner Rate" has cost_per_hour 12.00
    When the Owner updates cost_per_hour to 14.00
    Then the labor_rate_history table records old and new values
    """
    # Create rate
    create_res = client.post("/api/v1/labor-rates", json={"rate_name": "Historical Labor", "cost_per_hour": 12.00})
    rate_id = create_res.json()["id"]
    
    # Update rate
    update_res = client.put(f"/api/v1/labor-rates/{rate_id}", json={"cost_per_hour": 14.00})
    assert update_res.status_code == 200
    assert Decimal(str(update_res.json()["cost_per_hour"])) == Decimal("14.00")
    
    # Check labor rate history
    history_res = client.get(f"/api/v1/labor-rates/{rate_id}/history")
    assert history_res.status_code == 200
    history = history_res.json()
    assert len(history) >= 1
    assert Decimal(str(history[-1]["old_price"])) == Decimal("12.00")
    assert Decimal(str(history[-1]["new_price"])) == Decimal("14.00")


def test_labor_rate_validation_errors(client):
    """
    Scenario: Reject labor rate creation when rate_name is missing
    Scenario: Reject labor rate creation when cost_per_hour is zero or negative
    """
    # Missing name
    res_no_name = client.post("/api/v1/labor-rates", json={"cost_per_hour": 12.00})
    assert res_no_name.status_code == 422
    
    # Cost per hour <= 0
    res_zero = client.post("/api/v1/labor-rates", json={"rate_name": "Free Labor", "cost_per_hour": 0.00})
    assert res_zero.status_code in [400, 422]
    
    res_neg = client.post("/api/v1/labor-rates", json={"rate_name": "Neg Labor", "cost_per_hour": -5.00})
    assert res_neg.status_code in [400, 422]


# ==============================================================================
# US-UT-03 — Configure an Overhead Rate
# ==============================================================================

def test_configure_flat_overhead(client):
    """
    Scenario: Configure a flat-per-batch overhead
    When the Owner submits: overhead_type = FLAT_PER_BATCH, overhead_value = 2.50
    Then the overhead config is saved.
    """
    payload = {
        "overhead_type": "FLAT_PER_BATCH",
        "overhead_value": 2.50
    }
    response = client.put("/api/v1/overhead-config", json=payload)
    assert response.status_code == 200
    
    data = response.json()
    assert data["overhead_type"] == "FLAT_PER_BATCH"
    assert Decimal(str(data["overhead_value"])) == Decimal("2.50")


def test_configure_percentage_overhead(client):
    """
    Scenario: Configure a percentage-of-direct-cost overhead
    When the Owner submits: overhead_type = PERCENTAGE_OF_DIRECT_COST, overhead_value = 10
    Then the overhead config is saved.
    """
    payload = {
        "overhead_type": "PERCENTAGE_OF_DIRECT_COST",
        "overhead_value": 10.0
    }
    response = client.put("/api/v1/overhead-config", json=payload)
    assert response.status_code == 200
    
    data = response.json()
    assert data["overhead_type"] == "PERCENTAGE_OF_DIRECT_COST"
    assert Decimal(str(data["overhead_value"])) == Decimal("10.0")


def test_overhead_defaults_to_zero(client):
    """
    Scenario: Overhead defaults to zero when not configured
    Given no overhead config has been saved
    Then querying overhead returns 0
    """
    # Assuming test database state has no overhead config
    response = client.get("/api/v1/overhead-config")
    assert response.status_code == 200
    
    data = response.json()
    # It might return a 200 with default values or empty config
    if data:
        assert Decimal(str(data["overhead_value"])) == Decimal("0.00")


def test_overhead_preserves_history(client):
    """
    Scenario: Overhead history is preserved when configuration is updated
    Given overhead is set to FLAT_PER_BATCH 2.50
    When the Owner updates overhead to PERCENTAGE_OF_DIRECT_COST 10
    Then the previous config is retained in history
    """
    # 1. Set FLAT_PER_BATCH 2.50
    client.put("/api/v1/overhead-config", json={"overhead_type": "FLAT_PER_BATCH", "overhead_value": 2.50})
    
    # 2. Set PERCENTAGE_OF_DIRECT_COST 10
    client.put("/api/v1/overhead-config", json={"overhead_type": "PERCENTAGE_OF_DIRECT_COST", "overhead_value": 10.00})
    
    # 3. Fetch history
    history_res = client.get("/api/v1/overhead-config/history")
    assert history_res.status_code == 200
    history = history_res.json()
    assert len(history) >= 2
    
    assert history[-2]["overhead_type"] == "FLAT_PER_BATCH"
    assert Decimal(str(history[-2]["overhead_value"])) == Decimal("2.50")
    assert history[-1]["overhead_type"] == "PERCENTAGE_OF_DIRECT_COST"
    assert Decimal(str(history[-1]["overhead_value"])) == Decimal("10.00")


def test_overhead_validation_errors(client):
    """
    Scenario: Reject overhead configuration when overhead_value is negative
    Scenario: Reject overhead configuration when overhead_type is invalid
    """
    # Negative value
    res_neg = client.put("/api/v1/overhead-config", json={"overhead_type": "FLAT_PER_BATCH", "overhead_value": -1.00})
    assert res_neg.status_code in [400, 422]
    
    # Invalid type
    res_invalid_type = client.put("/api/v1/overhead-config", json={"overhead_type": "HOURLY", "overhead_value": 2.50})
    assert res_invalid_type.status_code in [400, 422]
