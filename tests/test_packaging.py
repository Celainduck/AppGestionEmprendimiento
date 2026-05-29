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
# US-PK-01 — Add a Packaging Item
# ==============================================================================

def test_add_packaging_item_success(client):
    """
    Scenario: Successfully add a packaging item
    When the Owner submits the following data: Kraft Box 500g, 0.35, per box
    Then the packaging item is saved as active and timestamps are recorded.
    """
    payload = {
        "name": "Kraft Box 500g",
        "unit_cost": 0.35,
        "unit_description": "per box"
    }
    response = client.post("/api/v1/packaging-items", json=payload)
    assert response.status_code == 201
    
    data = response.json()
    assert data["name"] == "Kraft Box 500g"
    assert Decimal(str(data["unit_cost"])) == Decimal("0.35")
    assert data["unit_description"] == "per box"
    assert data["is_active"] is True
    assert "created_at" in data
    assert "updated_at" in data


def test_add_packaging_item_with_optional_notes(client):
    """
    Scenario: Successfully add a packaging item with optional notes
    When the Owner submits valid required fields plus notes: "Use for cakes up to 500g"
    Then the packaging item is saved with the provided notes
    """
    payload = {
        "name": "Cake Cardboard",
        "unit_cost": 0.20,
        "unit_description": "per piece",
        "notes": "Use for cakes up to 500g"
    }
    response = client.post("/api/v1/packaging-items", json=payload)
    assert response.status_code == 201
    
    data = response.json()
    assert data["notes"] == "Use for cakes up to 500g"


def test_add_packaging_item_missing_name_fails(client):
    """
    Scenario: Reject submission when name is missing
    When the Owner submits the form without a name
    Then the system returns a validation error
    """
    payload = {
        "unit_cost": 0.35,
        "unit_description": "per box"
    }
    response = client.post("/api/v1/packaging-items", json=payload)
    assert response.status_code == 422
    assert any(err["loc"][-1] == "name" for err in response.json().get("detail", []))


def test_add_packaging_item_invalid_cost_fails(client):
    """
    Scenario: Reject submission when unit_cost is zero or negative
    When the Owner submits a unit_cost of 0
    Then the system returns a validation error
    """
    payload = {
        "name": "Plastic Box",
        "unit_cost": 0.00,
        "unit_description": "per unit"
    }
    response = client.post("/api/v1/packaging-items", json=payload)
    assert response.status_code in [400, 422]
    assert "unit_cost" in response.text


def test_add_packaging_item_missing_description_fails(client):
    """
    Scenario: Reject submission when unit_description is missing
    When the Owner submits the form without unit_description
    Then the system returns a validation error
    """
    payload = {
        "name": "Plastic Box",
        "unit_cost": 0.50
    }
    response = client.post("/api/v1/packaging-items", json=payload)
    assert response.status_code == 422
    assert any(err["loc"][-1] == "unit_description" for err in response.json().get("detail", []))


# ==============================================================================
# US-PK-02 — View the Packaging Catalog
# ==============================================================================

def test_packaging_catalog_columns(client):
    """
    Scenario: Display all active packaging items with correct columns
    Given 3 active packaging items exist
    When the Owner opens the Packaging Catalog page
    Then the list displays: name, unit_cost, unit_description, last_updated
    """
    for i in range(3):
        client.post("/api/v1/packaging-items", json={
            "name": f"Box Type {i}",
            "unit_cost": 0.10 + i,
            "unit_description": "per unit"
        })
        
    response = client.get("/api/v1/packaging-items")
    assert response.status_code == 200
    
    catalog = response.json()
    assert len(catalog) >= 3
    
    first_item = catalog[0]
    required_keys = {"name", "unit_cost", "unit_description", "updated_at"}
    assert required_keys.issubset(first_item.keys())


def test_packaging_catalog_search(client):
    """
    Scenario: Search packaging items by name
    Given the catalog contains "Kraft Box 500g" and "Plastic Bag"
    When the Owner searches for "kraft"
    Then only "Kraft Box 500g" is displayed
    """
    client.post("/api/v1/packaging-items", json={"name": "Kraft Box 500g B", "unit_cost": 0.35, "unit_description": "per box"})
    client.post("/api/v1/packaging-items", json={"name": "Plastic Bag B", "unit_cost": 0.05, "unit_description": "per bag"})
    
    response = client.get("/api/v1/packaging-items?search=kraft")
    assert response.status_code == 200
    
    results = response.json()
    names = [item["name"] for item in results]
    assert "Kraft Box 500g B" in names
    assert "Plastic Bag B" not in names


def test_packaging_catalog_sorting_cost(client):
    """
    Scenario: Sort packaging items by unit_cost ascending
    Given packaging items with costs 0.35, 0.10, and 0.80 exist
    When the Owner sorts by unit_cost ascending
    Then the item with cost 0.10 is displayed first
    """
    client.post("/api/v1/packaging-items", json={"name": "Medium Cost", "unit_cost": 0.35, "unit_description": "per unit"})
    client.post("/api/v1/packaging-items", json={"name": "Low Cost", "unit_cost": 0.10, "unit_description": "per unit"})
    client.post("/api/v1/packaging-items", json={"name": "High Cost", "unit_cost": 0.80, "unit_description": "per unit"})
    
    response = client.get("/api/v1/packaging-items?sort_by=unit_cost&sort_order=asc")
    assert response.status_code == 200
    
    results = response.json()
    test_results = [r for r in results if r["name"] in ["Medium Cost", "Low Cost", "High Cost"]]
    
    assert test_results[0]["name"] == "Low Cost"
    assert test_results[1]["name"] == "Medium Cost"
    assert test_results[2]["name"] == "High Cost"


def test_packaging_catalog_empty(client):
    """
    Scenario: Empty catalog shows appropriate message
    Given no active packaging items exist
    When the Owner opens the Packaging Catalog page
    Then an empty list is returned
    """
    response = client.get("/api/v1/packaging-items?search=nonexistent_box")
    assert response.status_code == 200
    assert len(response.json()) == 0


# ==============================================================================
# US-PK-03 — Update a Packaging Item's Cost
# ==============================================================================

def test_update_packaging_cost_success(client):
    """
    Scenario: Successfully update unit_cost and propagate to recipes
    Given a packaging item "Kraft Box 500g" with unit_cost 0.35 is used in 2 recipes
    When the Owner updates unit_cost to 0.40
    Then a packaging_price_history record is created with old_price 0.35 and new_price 0.40
    And the cost breakdown of those 2 recipes reflects the new unit_cost
    """
    # 1. Create packaging item
    res = client.post("/api/v1/packaging-items", json={"name": "Propagating Box", "unit_cost": 0.35, "unit_description": "per unit"})
    item_id = res.json()["id"]
    
    # 2. Setup labor rate
    labor_res = client.post("/api/v1/labor-rates", json={"rate_name": "Owner Rate", "cost_per_hour": 10.00})
    labor_id = labor_res.json()["id"]
    
    # 3. Create 2 recipes using this packaging item
    recipe_ids = []
    for i in range(2):
        recipe_res = client.post("/api/v1/recipes", json={
            "recipe_name": f"Recipe Packaging Test {i}",
            "batch_size": 1,
            "yield_unit": "piece",
            "production_time_minutes": 30.0,
            "energy_type": "NONE",
            "labor_rate_id": labor_id,
            "labor_hours": 0.5
        })
        recipe_id = recipe_res.json()["id"]
        recipe_ids.append(recipe_id)
        
        # Add packaging item line
        client.post(f"/api/v1/recipes/{recipe_id}/packaging-lines", json={
            "packaging_item_id": item_id,
            "quantity": 1.0
        })
        
    # 4. Verify initial recipe breakdown cost shows 0.35
    for rid in recipe_ids:
        bd_res = client.get(f"/api/v1/recipes/{rid}/cost-breakdown")
        assert Decimal(str(bd_res.json()["packaging_cost"])) == Decimal("0.35")
        
    # 5. Update unit_cost to 0.40
    update_res = client.put(f"/api/v1/packaging-items/{item_id}", json={"unit_cost": 0.40})
    assert update_res.status_code == 200
    
    # 6. Verify packaging_price_history
    history_res = client.get(f"/api/v1/packaging-items/{item_id}/price-history")
    assert history_res.status_code == 200
    history = history_res.json()
    assert len(history) >= 1
    assert Decimal(str(history[-1]["old_price"])) == Decimal("0.35")
    assert Decimal(str(history[-1]["new_price"])) == Decimal("0.40")
    
    # 7. Verify recipes cost propagation immediately
    for rid in recipe_ids:
        bd_res2 = client.get(f"/api/v1/recipes/{rid}/cost-breakdown")
        assert Decimal(str(bd_res2.json()["packaging_cost"])) == Decimal("0.40")


def test_update_packaging_affected_recipes_count(client):
    """
    Scenario: Confirmation dialog shows the number of affected recipes
    Given "Kraft Box 500g" is used in 2 recipes
    When the Owner begins editing the unit_cost of "Kraft Box 500g"
    Then the affected recipes count shows 2
    """
    res = client.post("/api/v1/packaging-items", json={"name": "Box Dialog Count", "unit_cost": 0.35, "unit_description": "per box"})
    item_id = res.json()["id"]
    
    labor_res = client.post("/api/v1/labor-rates", json={"rate_name": "Owner Rate", "cost_per_hour": 10.00})
    labor_id = labor_res.json()["id"]
    
    for i in range(2):
        recipe_res = client.post("/api/v1/recipes", json={
            "recipe_name": f"Recipe Dialog test {i}",
            "batch_size": 1,
            "yield_unit": "cake",
            "production_time_minutes": 30.0,
            "energy_type": "NONE",
            "labor_rate_id": labor_id,
            "labor_hours": 0.5
        })
        recipe_id = recipe_res.json()["id"]
        client.post(f"/api/v1/recipes/{recipe_id}/packaging-lines", json={"packaging_item_id": item_id, "quantity": 1.0})
        
    affected_res = client.get(f"/api/v1/packaging-items/{item_id}/affected-recipes")
    assert affected_res.status_code == 200
    assert affected_res.json()["count"] == 2


def test_update_packaging_cost_invalid(client):
    """
    Scenario: Reject update when new unit_cost is zero
    When the Owner submits a unit_cost update of 0
    Then the system returns a validation error and no history record is created
    """
    res = client.post("/api/v1/packaging-items", json={"name": "Plastic Ribbon", "unit_cost": 0.05, "unit_description": "per meter"})
    item_id = res.json()["id"]
    
    update_res = client.put(f"/api/v1/packaging-items/{item_id}", json={"unit_cost": 0.00})
    assert update_res.status_code in [400, 422]
    
    # Assert price history remains empty
    history_res = client.get(f"/api/v1/packaging-items/{item_id}/price-history")
    assert len(history_res.json()) == 0


# ==============================================================================
# US-PK-04 — Deactivate a Packaging Item
# ==============================================================================

def test_deactivate_packaging_unused(client):
    """
    Scenario: Deactivate a packaging item not used in any recipe
    Given an active packaging item "Old Label" is not used in any recipe
    When the Owner deactivates "Old Label"
    Then is_active is set to false
    And the record is not deleted from the database
    """
    res = client.post("/api/v1/packaging-items", json={"name": "Old Label A", "unit_cost": 0.02, "unit_description": "per label"})
    item_id = res.json()["id"]
    
    del_res = client.delete(f"/api/v1/packaging-items/{item_id}")
    assert del_res.status_code in [200, 204]
    
    # Assert soft deleted
    get_res = client.get(f"/api/v1/packaging-items/{item_id}")
    assert get_res.status_code == 200
    assert get_res.json()["is_active"] is False


def test_deactivate_packaging_used_warning(client):
    """
    Scenario: Warning shown when deactivating a packaging item used in active recipes
    Given a packaging item "Kraft Box 500g" is actively used in 3 recipes
    When the Owner attempts to deactivate "Kraft Box 500g"
    Then a warning is displayed
    """
    res = client.post("/api/v1/packaging-items", json={"name": "Box SD Warning", "unit_cost": 0.35, "unit_description": "per box"})
    item_id = res.json()["id"]
    
    labor_res = client.post("/api/v1/labor-rates", json={"rate_name": "Owner Rate", "cost_per_hour": 10.00})
    labor_id = labor_res.json()["id"]
    
    for i in range(3):
        recipe_res = client.post("/api/v1/recipes", json={
            "recipe_name": f"SD Warning Recipe {i}",
            "batch_size": 1,
            "yield_unit": "pie",
            "production_time_minutes": 30.0,
            "energy_type": "NONE",
            "labor_rate_id": labor_id,
            "labor_hours": 0.5
        })
        recipe_id = recipe_res.json()["id"]
        client.post(f"/api/v1/recipes/{recipe_id}/packaging-lines", json={"packaging_item_id": item_id, "quantity": 1.0})
        
    del_res = client.delete(f"/api/v1/packaging-items/{item_id}")
    # Soft delete should alert about 3 active dependencies
    assert del_res.status_code == 409
    assert "used in 3 recipes" in del_res.json()["detail"].lower()


# ==============================================================================
# US-PK-05 — Create a Packaging Kit
# ==============================================================================

def test_create_packaging_kit_success(client):
    """
    Scenario: Successfully create a packaging kit with multiple items
    Given active packaging items Box (0.35), Label (0.05), Ribbon (0.10) exist
    When the Owner creates a kit named "Celebration Cake Kit"
    Then the kit is saved with total_cost 0.50 (auto-calculated)
    """
    # Create items
    box_id = client.post("/api/v1/packaging-items", json={"name": "Celebration Box", "unit_cost": 0.35, "unit_description": "per box"}).json()["id"]
    label_id = client.post("/api/v1/packaging-items", json={"name": "Celebration Label", "unit_cost": 0.05, "unit_description": "per label"}).json()["id"]
    ribbon_id = client.post("/api/v1/packaging-items", json={"name": "Celebration Ribbon", "unit_cost": 0.10, "unit_description": "per ribbon"}).json()["id"]
    
    kit_payload = {
        "name": "Celebration Cake Kit",
        "lines": [
            {"packaging_item_id": box_id, "quantity": 1.0},
            {"packaging_item_id": label_id, "quantity": 1.0},
            {"packaging_item_id": ribbon_id, "quantity": 1.0}
        ]
    }
    response = client.post("/api/v1/packaging-kits", json=kit_payload)
    assert response.status_code == 201
    
    data = response.json()
    assert data["name"] == "Celebration Cake Kit"
    assert Decimal(str(data["total_cost"])) == Decimal("0.50")


def test_assign_kit_to_recipe(client):
    """
    Scenario: Assign a kit to a recipe as a single packaging line
    Given a kit "Celebration Cake Kit" with total_cost 0.50 exists
    When the Owner adds "Celebration Cake Kit" to recipe "Birthday Cake" with quantity 1
    Then a recipe packaging line is created with line_total = 0.50
    """
    # 1. Create kit
    box_id = client.post("/api/v1/packaging-items", json={"name": "Kit Box", "unit_cost": 0.50, "unit_description": "per box"}).json()["id"]
    kit_res = client.post("/api/v1/packaging-kits", json={
        "name": "Simple Kit",
        "lines": [{"packaging_item_id": box_id, "quantity": 1.0}]
    })
    kit_id = kit_res.json()["id"]
    
    # 2. Setup recipe
    labor_res = client.post("/api/v1/labor-rates", json={"rate_name": "Owner Rate", "cost_per_hour": 10.00})
    labor_id = labor_res.json()["id"]
    recipe_res = client.post("/api/v1/recipes", json={
        "recipe_name": "Birthday Cake B",
        "batch_size": 1,
        "yield_unit": "cake",
        "production_time_minutes": 30.0,
        "energy_type": "NONE",
        "labor_rate_id": labor_id,
        "labor_hours": 0.5
    })
    recipe_id = recipe_res.json()["id"]
    
    # 3. Add kit to recipe
    line_res = client.post(f"/api/v1/recipes/{recipe_id}/packaging-lines", json={
        "packaging_kit_id": kit_id,
        "quantity": 1.0
    })
    assert line_res.status_code == 201
    assert Decimal(str(line_res.json()["line_total"])) == Decimal("0.50")


def test_edit_kit_item_cost_propagates(client):
    """
    Scenario: Editing a kit item cost recalculates kit total and propagates to recipes
    Given kit "Celebration Cake Kit" has total_cost 0.50 and is used in 1 recipe
    When the Owner updates the "Box" unit_cost to 0.45
    Then the kit's total_cost updates to 0.60
    And the affected recipe's packaging cost reflects the new total (0.60)
    """
    # 1. Create items
    box_res = client.post("/api/v1/packaging-items", json={"name": "Celebration Box X", "unit_cost": 0.35, "unit_description": "per box"})
    box_id = box_res.json()["id"]
    label_id = client.post("/api/v1/packaging-items", json={"name": "Celebration Label X", "unit_cost": 0.15, "unit_description": "per label"}).json()["id"]
    
    # 2. Create Kit (0.35 + 0.15 = 0.50)
    kit_res = client.post("/api/v1/packaging-kits", json={
        "name": "Celebration Kit X",
        "lines": [
            {"packaging_item_id": box_id, "quantity": 1.0},
            {"packaging_item_id": label_id, "quantity": 1.0}
        ]
    })
    kit_id = kit_res.json()["id"]
    
    # 3. Create Recipe using kit
    labor_res = client.post("/api/v1/labor-rates", json={"rate_name": "Owner Rate", "cost_per_hour": 10.00})
    labor_id = labor_res.json()["id"]
    recipe_res = client.post("/api/v1/recipes", json={
        "recipe_name": "Cake with Kit",
        "batch_size": 1,
        "yield_unit": "cake",
        "production_time_minutes": 30.0,
        "energy_type": "NONE",
        "labor_rate_id": labor_id,
        "labor_hours": 0.5
    })
    recipe_id = recipe_res.json()["id"]
    
    # Add Kit line
    client.post(f"/api/v1/recipes/{recipe_id}/packaging-lines", json={
        "packaging_kit_id": kit_id,
        "quantity": 1.0
    })
    
    # 4. Verify initial cost breakdown is 0.50
    bd_res = client.get(f"/api/v1/recipes/{recipe_id}/cost-breakdown")
    assert Decimal(str(bd_res.json()["packaging_cost"])) == Decimal("0.50")
    
    # 5. Update Box cost to 0.45 (total kit cost should become 0.45 + 0.15 = 0.60)
    client.put(f"/api/v1/packaging-items/{box_id}", json={"unit_cost": 0.45})
    
    # 6. Verify Kit cost is recalculated to 0.60
    get_kit = client.get(f"/api/v1/packaging-kits/{kit_id}")
    assert Decimal(str(get_kit.json()["total_cost"])) == Decimal("0.60")
    
    # 7. Verify Recipe cost propagates to 0.60
    bd_res2 = client.get(f"/api/v1/recipes/{recipe_id}/cost-breakdown")
    assert Decimal(str(bd_res2.json()["packaging_cost"])) == Decimal("0.60")


def test_create_kit_validation_errors(client):
    """
    Scenario: Reject kit creation when name is missing
    Scenario: Reject kit creation with no packaging items
    Scenario: Reject kit item with quantity of zero
    """
    box_id = client.post("/api/v1/packaging-items", json={"name": "Some Box", "unit_cost": 0.50, "unit_description": "per box"}).json()["id"]
    
    # Missing name
    res_no_name = client.post("/api/v1/packaging-kits", json={
        "lines": [{"packaging_item_id": box_id, "quantity": 1.0}]
    })
    assert res_no_name.status_code == 422
    
    # No items
    res_no_items = client.post("/api/v1/packaging-kits", json={
        "name": "Empty Kit",
        "lines": []
    })
    assert res_no_items.status_code in [400, 422]
    
    # Quantity 0
    res_qty_zero = client.post("/api/v1/packaging-kits", json={
        "name": "Invalid Kit",
        "lines": [{"packaging_item_id": box_id, "quantity": 0.0}]
    })
    assert res_qty_zero.status_code in [400, 422]
