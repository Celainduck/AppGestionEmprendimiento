import pytest
from fastapi.testclient import TestClient
from decimal import Decimal
import uuid

# ==============================================================================
# TDD Phase: Red.
# The following import is expected to fail because the app does not exist yet.
# ==============================================================================
try:
    from src.main import app
except ModuleNotFoundError:
    # We define a dummy object so pytest can collect the test functions even if 
    # the module is missing, allowing it to fail cleanly at runtime rather than 
    # parsing/collection time if desired, or let it fail on import.
    # To strictly follow TDD, let's keep the import active so it raises 
    # ModuleNotFoundError during test collection, which is a classic TDD red phase!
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
# US-RM-01 — Add a New Ingredient
# ==============================================================================

def test_add_solid_ingredient_success(client):
    """
    Scenario: Successfully add a solid ingredient (GRAM)
    Given the Owner is on the "Add Ingredient" form
    When the Owner submits the following data: Wheat Flour, GRAM, 1000, 1.50
    Then the system saves the ingredient with status active, auto-calculates
    cost_per_base_unit as 0.001500, sets price_source to "MANUAL", and records timestamps.
    """
    payload = {
        "name": "Wheat Flour",
        "base_unit": "GRAM",
        "purchase_quantity_in_base_unit": 1000.0,
        "purchase_price": 1.50
    }
    response = client.post("/api/v1/ingredients", json=payload)
    assert response.status_code == 201
    
    data = response.json()
    assert data["name"] == "Wheat Flour"
    assert data["base_unit"] == "GRAM"
    assert Decimal(str(data["purchase_quantity_in_base_unit"])) == Decimal("1000.0")
    assert Decimal(str(data["purchase_price"])) == Decimal("1.50")
    assert Decimal(str(data["cost_per_base_unit"])) == Decimal("0.001500")
    assert data["price_source"] == "MANUAL"
    assert data["is_active"] is True
    assert "created_at" in data
    assert "updated_at" in data


def test_add_liquid_ingredient_success(client):
    """
    Scenario: Successfully add a liquid ingredient (MILLILITER)
    Given the Owner is on the "Add Ingredient" form
    When the Owner submits the following data: Whole Milk, MILLILITER, 1000, 0.90
    Then the system saves the ingredient with status active, auto-calculates
    cost_per_base_unit as 0.000900, and sets price_source to "MANUAL".
    """
    payload = {
        "name": "Whole Milk",
        "base_unit": "MILLILITER",
        "purchase_quantity_in_base_unit": 1000.0,
        "purchase_price": 0.90
    }
    response = client.post("/api/v1/ingredients", json=payload)
    assert response.status_code == 201
    
    data = response.json()
    assert data["name"] == "Whole Milk"
    assert data["base_unit"] == "MILLILITER"
    assert Decimal(str(data["purchase_quantity_in_base_unit"])) == Decimal("1000.0")
    assert Decimal(str(data["purchase_price"])) == Decimal("0.90")
    assert Decimal(str(data["cost_per_base_unit"])) == Decimal("0.000900")
    assert data["price_source"] == "MANUAL"


def test_add_ingredient_with_optional_fields(client):
    """
    Scenario: Successfully add an ingredient with optional fields
    Given the Owner is on the "Add Ingredient" form
    When the Owner submits valid required fields plus category and notes
    Then the ingredient is saved with the provided category and notes
    """
    # Create category first to get a valid category ID
    cat_payload = {"name": "Dairy"}
    cat_res = client.post("/api/v1/ingredient-categories", json=cat_payload)
    assert cat_res.status_code == 201
    category_id = cat_res.json()["id"]

    payload = {
        "name": "Heavy Cream",
        "base_unit": "MILLILITER",
        "purchase_quantity_in_base_unit": 500.0,
        "purchase_price": 2.50,
        "category_id": category_id,
        "notes": "Full-fat only"
    }
    response = client.post("/api/v1/ingredients", json=payload)
    assert response.status_code == 201
    
    data = response.json()
    assert data["category_id"] == category_id
    assert data["notes"] == "Full-fat only"


def test_add_ingredient_missing_name_fails(client):
    """
    Scenario: Reject submission when ingredient name is missing
    When the Owner submits the form without a name
    Then the system returns a validation error: "name is required"
    And no ingredient record is created
    """
    payload = {
        "base_unit": "GRAM",
        "purchase_quantity_in_base_unit": 1000.0,
        "purchase_price": 1.50
    }
    response = client.post("/api/v1/ingredients", json=payload)
    assert response.status_code == 422  # FastAPI validation error
    
    # Assert validation error message indicates name is missing
    errors = response.json().get("detail", [])
    assert any(err["loc"][-1] == "name" for err in errors)


def test_add_ingredient_invalid_price_fails(client):
    """
    Scenario: Reject submission when purchase_price is zero or negative
    When the Owner submits a purchase_price of 0
    Then the system returns a validation error: "purchase_price must be greater than zero"
    """
    payload = {
        "name": "Salt",
        "base_unit": "GRAM",
        "purchase_quantity_in_base_unit": 1000.0,
        "purchase_price": 0.00
    }
    response = client.post("/api/v1/ingredients", json=payload)
    assert response.status_code == 422 or response.status_code == 400
    
    # Assert validation message is present
    error_msg = response.text
    assert "purchase_price" in error_msg


def test_add_ingredient_invalid_quantity_fails(client):
    """
    Scenario: Reject submission when purchase_quantity_in_base_unit is zero or negative
    When the Owner submits a purchase_quantity_in_base_unit of 0
    Then the system returns a validation error: "purchase_quantity_in_base_unit must be greater than zero"
    """
    payload = {
        "name": "Baking Powder",
        "base_unit": "GRAM",
        "purchase_quantity_in_base_unit": -10.0,
        "purchase_price": 1.00
    }
    response = client.post("/api/v1/ingredients", json=payload)
    assert response.status_code == 422 or response.status_code == 400
    assert "purchase_quantity_in_base_unit" in response.text


def test_add_ingredient_duplicate_name_fails(client):
    """
    Scenario: Reject duplicate ingredient name (case-insensitive)
    Given an active ingredient named "Wheat Flour" already exists
    When the Owner tries to add a new ingredient named "wheat flour"
    Then the system returns a validation error: "An ingredient with this name already exists"
    """
    payload_1 = {
        "name": "Wheat Flour",
        "base_unit": "GRAM",
        "purchase_quantity_in_base_unit": 1000.0,
        "purchase_price": 1.50
    }
    client.post("/api/v1/ingredients", json=payload_1)
    
    payload_2 = {
        "name": "wheat flour",
        "base_unit": "GRAM",
        "purchase_quantity_in_base_unit": 500.0,
        "purchase_price": 0.80
    }
    response = client.post("/api/v1/ingredients", json=payload_2)
    assert response.status_code == 400 or response.status_code == 409
    assert "already exists" in response.json().get("detail", "").lower()


def test_add_ingredient_invalid_unit_fails(client):
    """
    Scenario: Reject an invalid base_unit value
    When the Owner submits a base_unit of "KILOGRAM"
    Then the system returns a validation error: "base_unit must be GRAM or MILLILITER"
    """
    payload = {
        "name": "Wheat Flour",
        "base_unit": "KILOGRAM",
        "purchase_quantity_in_base_unit": 1.0,
        "purchase_price": 1.50
    }
    response = client.post("/api/v1/ingredients", json=payload)
    assert response.status_code == 422 or response.status_code == 400
    assert "base_unit" in response.text


def test_price_source_not_editable(client):
    """
    Scenario: price_source field is not exposed or editable by the user
    When the Owner submits "price_source" as "API"
    Then it is either ignored (defaults to MANUAL) or rejected
    """
    payload = {
        "name": "Yeast",
        "base_unit": "GRAM",
        "purchase_quantity_in_base_unit": 100.0,
        "purchase_price": 2.00,
        "price_source": "API"  # Trying to override price_source
    }
    response = client.post("/api/v1/ingredients", json=payload)
    assert response.status_code in [201, 422, 400]
    
    # If the system ignores/overrides it:
    if response.status_code == 201:
        assert response.json()["price_source"] == "MANUAL"


# ==============================================================================
# US-RM-02 — View the Ingredient Catalog
# ==============================================================================

def test_catalog_columns(client):
    """
    Scenario: Display all active ingredients with correct columns
    Given 5 active ingredients exist in the system
    When the Owner opens the Ingredient Catalog page
    Then the list displays name, category_id, base_unit, purchase_quantity_in_base_unit,
         purchase_price, cost_per_base_unit, updated_at
    """
    # Create 5 ingredients
    for i in range(5):
        client.post("/api/v1/ingredients", json={
            "name": f"Ingredient {i}",
            "base_unit": "GRAM",
            "purchase_quantity_in_base_unit": 1000.0,
            "purchase_price": 1.00 + i
        })
        
    response = client.get("/api/v1/ingredients")
    assert response.status_code == 200
    
    catalog = response.json()
    assert len(catalog) >= 5
    
    # Verify columns are in the schema
    first_item = catalog[0]
    required_keys = {
        "name", "category_id", "base_unit", 
        "purchase_quantity_in_base_unit", "purchase_price", 
        "cost_per_base_unit", "updated_at"
    }
    assert required_keys.issubset(first_item.keys())


def test_catalog_search(client):
    """
    Scenario: Search ingredients by name
    Given the catalog contains ingredients "Wheat Flour", "Rice Flour", and "Whole Milk"
    When the Owner searches for "flour"
    Then the list shows "Wheat Flour" and "Rice Flour" and not "Whole Milk"
    """
    client.post("/api/v1/ingredients", json={"name": "Wheat Flour", "base_unit": "GRAM", "purchase_quantity_in_base_unit": 1000.0, "purchase_price": 1.50})
    client.post("/api/v1/ingredients", json={"name": "Rice Flour", "base_unit": "GRAM", "purchase_quantity_in_base_unit": 1000.0, "purchase_price": 2.00})
    client.post("/api/v1/ingredients", json={"name": "Whole Milk", "base_unit": "MILLILITER", "purchase_quantity_in_base_unit": 1000.0, "purchase_price": 0.90})
    
    response = client.get("/api/v1/ingredients?search=flour")
    assert response.status_code == 200
    
    results = response.json()
    names = [item["name"] for item in results]
    
    assert "Wheat Flour" in names
    assert "Rice Flour" in names
    assert "Whole Milk" not in names


def test_catalog_filter_category(client):
    """
    Scenario: Filter ingredients by category
    Given the catalog contains ingredients in categories "Dairy" and "Grains"
    When the Owner filters by category "Dairy"
    Then only ingredients in the "Dairy" category are displayed
    """
    # Create Grains category
    grains_res = client.post("/api/v1/ingredient-categories", json={"name": "Grains"})
    grains_id = grains_res.json()["id"]
    
    # Create Dairy category
    dairy_res = client.post("/api/v1/ingredient-categories", json={"name": "Dairy"})
    dairy_id = dairy_res.json()["id"]
    
    client.post("/api/v1/ingredients", json={"name": "Spelt Flour", "base_unit": "GRAM", "purchase_quantity_in_base_unit": 1000.0, "purchase_price": 3.00, "category_id": grains_id})
    client.post("/api/v1/ingredients", json={"name": "Butter", "base_unit": "GRAM", "purchase_quantity_in_base_unit": 200.0, "purchase_price": 2.20, "category_id": dairy_id})
    
    response = client.get(f"/api/v1/ingredients?category_id={dairy_id}")
    assert response.status_code == 200
    
    results = response.json()
    names = [item["name"] for item in results]
    
    assert "Butter" in names
    assert "Spelt Flour" not in names


def test_catalog_sorting_cost(client):
    """
    Scenario: Sort ingredients by cost_per_base_unit ascending
    Given the catalog contains multiple ingredients with different costs
    When the Owner sorts by "cost_per_base_unit" ascending
    Then the ingredient with the lowest cost_per_base_unit is displayed first
    """
    # Create Wheat Flour: 1.50 / 1000 = 0.001500
    client.post("/api/v1/ingredients", json={"name": "Flour A", "base_unit": "GRAM", "purchase_quantity_in_base_unit": 1000.0, "purchase_price": 1.50})
    # Create Salt: 2.00 / 100 = 0.020000
    client.post("/api/v1/ingredients", json={"name": "Salt A", "base_unit": "GRAM", "purchase_quantity_in_base_unit": 100.0, "purchase_price": 2.00})
    # Create Baking Powder: 0.50 / 1000 = 0.000500
    client.post("/api/v1/ingredients", json={"name": "Powder A", "base_unit": "GRAM", "purchase_quantity_in_base_unit": 1000.0, "purchase_price": 0.50})
    
    response = client.get("/api/v1/ingredients?sort_by=cost_per_base_unit&sort_order=asc")
    assert response.status_code == 200
    
    results = response.json()
    # Filter to only get our test ingredients to avoid test pollution from other tests
    test_results = [r for r in results if r["name"] in ["Flour A", "Salt A", "Powder A"]]
    
    assert test_results[0]["name"] == "Powder A"      # 0.000500
    assert test_results[1]["name"] == "Flour A"       # 0.001500
    assert test_results[2]["name"] == "Salt A"        # 0.020000


def test_catalog_sorting_updated(client):
    """
    Scenario: Sort ingredients by last_updated descending
    Given the catalog contains multiple ingredients with different update timestamps
    When the Owner sorts by "last_updated" descending
    Then the most recently updated ingredient is displayed first
    """
    res1 = client.post("/api/v1/ingredients", json={"name": "Old Flour", "base_unit": "GRAM", "purchase_quantity_in_base_unit": 1000.0, "purchase_price": 1.50})
    res2 = client.post("/api/v1/ingredients", json={"name": "New Sugar", "base_unit": "GRAM", "purchase_quantity_in_base_unit": 1000.0, "purchase_price": 1.20})
    
    # Update Old Flour to make it the most recently updated
    ing_id = res1.json()["id"]
    client.put(f"/api/v1/ingredients/{ing_id}", json={"purchase_price": 1.60})
    
    response = client.get("/api/v1/ingredients?sort_by=updated_at&sort_order=desc")
    assert response.status_code == 200
    
    results = response.json()
    test_results = [r for r in results if r["name"] in ["Old Flour", "New Sugar"]]
    
    # Old Flour should be first because it was updated last
    assert test_results[0]["name"] == "Old Flour"


def test_catalog_pagination(client):
    """
    Scenario: Paginate the ingredient list (default 20 per page)
    Given 45 active ingredients exist in the system
    When the Owner opens page 1 of the Ingredient Catalog
    Then exactly 20 ingredients are displayed
    And pagination controls/metadata show 3 pages total
    """
    # Create 45 ingredients (we bypass if they are already created, but let's make sure we have at least 45)
    for i in range(45):
        client.post("/api/v1/ingredients", json={
            "name": f"Paginated Ing {i}",
            "base_unit": "GRAM",
            "purchase_quantity_in_base_unit": 1000.0,
            "purchase_price": 1.00
        })
        
    response = client.get("/api/v1/ingredients?page=1&page_size=20")
    assert response.status_code == 200
    
    # Usually in paginated APIs, metadata is returned in headers or inside a wrapper.
    # Let's assume pagination metadata in body structure: {"items": [...], "total_items": 45, "page": 1, "page_size": 20, "total_pages": 3}
    # Or in response headers: X-Total-Count, X-Total-Pages.
    # We will assume a wrapper body format for standard rich APIs.
    data = response.json()
    if isinstance(data, dict) and "items" in data:
        assert len(data["items"]) == 20
        assert data["total_pages"] == 3
        assert data["total_items"] >= 45
    else:
        # Alternatively, if direct array return with header headers
        assert len(data) == 20
        assert int(response.headers.get("X-Total-Pages", 0)) >= 3


def test_catalog_empty(client):
    """
    Scenario: Empty catalog shows appropriate message
    Given no active ingredients exist in the system
    When the Owner opens the Ingredient Catalog page
    Then a message "No ingredients found" is displayed (or returns empty list)
    """
    # Assuming empty database or test isolation
    # We can query archived or active with a search term that doesn't exist
    response = client.get("/api/v1/ingredients?search=nonexistent_ingredient_xyz")
    assert response.status_code == 200
    
    data = response.json()
    if isinstance(data, dict) and "items" in data:
        assert len(data["items"]) == 0
    else:
        assert len(data) == 0


def test_catalog_search_no_results(client):
    """
    Scenario: Search with no matching results
    Given the catalog contains "Wheat Flour" and "Whole Milk"
    When the Owner searches for "vanilla"
    Then the list is empty
    """
    client.post("/api/v1/ingredients", json={"name": "Wheat Flour B", "base_unit": "GRAM", "purchase_quantity_in_base_unit": 1000.0, "purchase_price": 1.50})
    client.post("/api/v1/ingredients", json={"name": "Whole Milk B", "base_unit": "MILLILITER", "purchase_quantity_in_base_unit": 1000.0, "purchase_price": 0.90})
    
    response = client.get("/api/v1/ingredients?search=vanilla")
    assert response.status_code == 200
    
    results = response.json()
    names = [item["name"] for item in (results.get("items", results) if isinstance(results, dict) else results)]
    assert "Wheat Flour B" not in names
    assert "Whole Milk B" not in names


def test_catalog_excludes_inactive(client):
    """
    Scenario: Inactive ingredients do not appear in the main catalog
    Given one soft-deleted ingredient "Old Sugar" exists (is_active = false)
    When the Owner opens the Ingredient Catalog page
    Then "Old Sugar" is not displayed in the active list
    """
    res = client.post("/api/v1/ingredients", json={"name": "Old Sugar", "base_unit": "GRAM", "purchase_quantity_in_base_unit": 1000.0, "purchase_price": 1.20})
    ing_id = res.json()["id"]
    
    # Soft delete/deactivate
    del_res = client.delete(f"/api/v1/ingredients/{ing_id}")
    assert del_res.status_code in [200, 204]
    
    # Get active catalog
    catalog_res = client.get("/api/v1/ingredients")
    assert catalog_res.status_code == 200
    
    catalog = catalog_res.json()
    names = [item["name"] for item in (catalog.get("items", catalog) if isinstance(catalog, dict) else catalog)]
    assert "Old Sugar" not in names


# ==============================================================================
# US-RM-03 — Update an Ingredient's Price
# ==============================================================================

def test_update_price_recalculates_cost(client):
    """
    Scenario: Successfully update purchase_price and recalculate cost_per_base_unit
    Given an active ingredient "Wheat Flour" with purchase_price 1.50 and purchase_quantity_in_base_unit 1000
    When the Owner updates purchase_price to 1.80
    Then cost_per_base_unit is recalculated as 0.001800
    And a price_history record is created with old_price 1.50, new_price 1.80, source MANUAL
    """
    res = client.post("/api/v1/ingredients", json={
        "name": "Flour Update Price", 
        "base_unit": "GRAM", 
        "purchase_quantity_in_base_unit": 1000.0, 
        "purchase_price": 1.50
    })
    ing_id = res.json()["id"]
    
    # Update price
    update_res = client.put(f"/api/v1/ingredients/{ing_id}", json={"purchase_price": 1.80})
    assert update_res.status_code == 200
    
    data = update_res.json()
    assert Decimal(str(data["purchase_price"])) == Decimal("1.80")
    assert Decimal(str(data["cost_per_base_unit"])) == Decimal("0.001800")
    
    # Check Price History
    history_res = client.get(f"/api/v1/ingredients/{ing_id}/price-history")
    assert history_res.status_code == 200
    
    history = history_res.json()
    assert len(history) >= 1
    
    last_log = history[-1]
    assert Decimal(str(last_log["old_price"])) == Decimal("1.50")
    assert Decimal(str(last_log["new_price"])) == Decimal("1.80")
    assert last_log["price_source"] == "MANUAL"
    assert "changed_at" in last_log


def test_update_quantity_recalculates_cost(client):
    """
    Scenario: Successfully update purchase_quantity_in_base_unit and recalculate cost
    Given an active ingredient "Whole Milk" with purchase_price 0.90 and purchase_quantity_in_base_unit 1000
    When the Owner updates purchase_quantity_in_base_unit to 2000
    Then cost_per_base_unit is recalculated as 0.000450
    And a price_history record is created
    """
    res = client.post("/api/v1/ingredients", json={
        "name": "Milk Update Qty", 
        "base_unit": "MILLILITER", 
        "purchase_quantity_in_base_unit": 1000.0, 
        "purchase_price": 0.90
    })
    ing_id = res.json()["id"]
    
    # Update quantity
    update_res = client.put(f"/api/v1/ingredients/{ing_id}", json={"purchase_quantity_in_base_unit": 2000.0})
    assert update_res.status_code == 200
    
    data = update_res.json()
    assert Decimal(str(data["purchase_quantity_in_base_unit"])) == Decimal("2000.0")
    assert Decimal(str(data["cost_per_base_unit"])) == Decimal("0.000450")
    
    # History record should exist
    history_res = client.get(f"/api/v1/ingredients/{ing_id}/price-history")
    assert history_res.status_code == 200
    assert len(history_res.json()) >= 1


def test_update_price_affected_recipes_count(client):
    """
    Scenario: Confirmation dialog shows the number of affected recipes
    Given an ingredient "Butter" is used in 3 active recipes
    When the Owner begins editing the purchase_price of "Butter"
    Then a confirmation dialog is shown (simulated by querying affected-recipes count)
    """
    # Create ingredient
    ing_res = client.post("/api/v1/ingredients", json={"name": "Butter Recipe Count", "base_unit": "GRAM", "purchase_quantity_in_base_unit": 1000.0, "purchase_price": 5.00})
    ing_id = ing_res.json()["id"]
    
    # Setup Labor Rate (required for recipe creation in Sprint 1 PRD)
    labor_res = client.post("/api/v1/labor-rates", json={"rate_name": "Owner Rate", "cost_per_hour": 12.00})
    labor_id = labor_res.json()["id"]
    
    # Create 3 active recipes using the ingredient
    for i in range(3):
        recipe_res = client.post("/api/v1/recipes", json={
            "recipe_name": f"Recipe With Butter {i}",
            "batch_size": 12,
            "yield_unit": "slices",
            "production_time_minutes": 90.0,
            "energy_type": "ELECTRIC",
            "labor_rate_id": labor_id,
            "labor_hours": 1.5
        })
        recipe_id = recipe_res.json()["id"]
        
        # Add ingredient line
        line_payload = {
            "ingredient_id": ing_id,
            "quantity_in_base_unit": 100.0
        }
        client.post(f"/api/v1/recipes/{recipe_id}/ingredient-lines", json=line_payload)
        
        # Publish recipe to ACTIVE
        client.put(f"/api/v1/recipes/{recipe_id}/publish")
        
    # Get affected recipes endpoint
    affected_res = client.get(f"/api/v1/ingredients/{ing_id}/affected-recipes")
    assert affected_res.status_code == 200
    
    data = affected_res.json()
    assert data["count"] == 3
    assert len(data["recipes"]) == 3


def test_update_price_propagates_to_recipe_breakdown(client):
    """
    Scenario: Cost breakdown of affected recipes reflects the updated cost immediately
    Given an ingredient "Sugar" is used in recipe "Vanilla Cake"
    And the Owner updates the purchase_price of "Sugar"
    When the Owner views the cost breakdown of "Vanilla Cake"
    Then the raw material cost for "Sugar" reflects the new cost_per_base_unit
    """
    # 1. Create Sugar
    sugar_res = client.post("/api/v1/ingredients", json={"name": "Sugar A", "base_unit": "GRAM", "purchase_quantity_in_base_unit": 1000.0, "purchase_price": 1.20})
    sugar_id = sugar_res.json()["id"]
    
    # 2. Setup labor rate
    labor_res = client.post("/api/v1/labor-rates", json={"rate_name": "Owner Rate", "cost_per_hour": 10.00})
    labor_id = labor_res.json()["id"]
    
    # 3. Create Vanilla Cake recipe
    recipe_res = client.post("/api/v1/recipes", json={
        "recipe_name": "Vanilla Cake A",
        "batch_size": 1,
        "yield_unit": "cake",
        "production_time_minutes": 60.0,
        "energy_type": "NONE",
        "labor_rate_id": labor_id,
        "labor_hours": 1.0
    })
    recipe_id = recipe_res.json()["id"]
    
    # 4. Add 250g of Sugar (Cost should be 0.25 * 1.20 = 0.30)
    line_payload = {
        "ingredient_id": sugar_id,
        "quantity_in_base_unit": 250.0
    }
    client.post(f"/api/v1/recipes/{recipe_id}/ingredient-lines", json=line_payload)
    
    # 5. Fetch cost breakdown before update
    breakdown_res_1 = client.get(f"/api/v1/recipes/{recipe_id}/cost-breakdown")
    assert breakdown_res_1.status_code == 200
    assert Decimal(str(breakdown_res_1.json()["raw_material_cost"])) == Decimal("0.30")
    
    # 6. Update Sugar price to 2.40 (cost per base unit = 0.002400)
    client.put(f"/api/v1/ingredients/{sugar_id}", json={"purchase_price": 2.40})
    
    # 7. Fetch cost breakdown after update - should reflect immediate propagation
    breakdown_res_2 = client.get(f"/api/v1/recipes/{recipe_id}/cost-breakdown")
    assert breakdown_res_2.status_code == 200
    # Cost should now be 250g * 0.002400 = 0.60
    assert Decimal(str(breakdown_res_2.json()["raw_material_cost"])) == Decimal("0.60")


def test_update_price_zero_or_negative_fails(client):
    """
    Scenario: Reject update when new purchase_price is zero or negative
    When the Owner submits a purchase_price update of 0 or -1.00
    Then the system returns a validation error
    And no price_history record is created
    """
    res = client.post("/api/v1/ingredients", json={"name": "Salt B", "base_unit": "GRAM", "purchase_quantity_in_base_unit": 100.0, "purchase_price": 1.00})
    ing_id = res.json()["id"]
    
    # Try updating price to 0
    res_zero = client.put(f"/api/v1/ingredients/{ing_id}", json={"purchase_price": 0.00})
    assert res_zero.status_code in [400, 422]
    
    # Try updating price to negative
    res_neg = client.put(f"/api/v1/ingredients/{ing_id}", json={"purchase_price": -1.50})
    assert res_neg.status_code in [400, 422]
    
    # Verify no price history logs were created
    history_res = client.get(f"/api/v1/ingredients/{ing_id}/price-history")
    assert history_res.status_code == 200
    assert len(history_res.json()) == 0


def test_update_price_unaffected_recipes_count(client):
    """
    Scenario: Price update on ingredient with no linked recipes shows zero affected
    Given an active ingredient "Saffron" is not used in any recipe
    When the Owner begins editing the purchase_price of "Saffron"
    Then the affected recipes count shows 0
    """
    ing_res = client.post("/api/v1/ingredients", json={"name": "Saffron A", "base_unit": "GRAM", "purchase_quantity_in_base_unit": 10.0, "purchase_price": 15.00})
    ing_id = ing_res.json()["id"]
    
    affected_res = client.get(f"/api/v1/ingredients/{ing_id}/affected-recipes")
    assert affected_res.status_code == 200
    assert affected_res.json()["count"] == 0


# ==============================================================================
# US-RM-04 — Soft-Delete an Ingredient
# ==============================================================================

def test_soft_delete_unused_ingredient(client):
    """
    Scenario: Deactivate an ingredient not used in any active recipe
    Given an active ingredient "Old Yeast" is not used in any active recipe
    When the Owner deactivates "Old Yeast"
    Then the ingredient's is_active flag is set to false
    And the underlying data record is not deleted from the database
    """
    res = client.post("/api/v1/ingredients", json={"name": "Old Yeast A", "base_unit": "GRAM", "purchase_quantity_in_base_unit": 100.0, "purchase_price": 2.00})
    ing_id = res.json()["id"]
    
    # Delete (soft delete)
    delete_res = client.delete(f"/api/v1/ingredients/{ing_id}")
    assert delete_res.status_code in [200, 204]
    
    # Verify it is deactivated but still fetchable directly by ID
    get_res = client.get(f"/api/v1/ingredients/{ing_id}")
    assert get_res.status_code == 200
    assert get_res.json()["is_active"] is False


def test_soft_delete_in_archived_view(client):
    """
    Scenario: Deactivated ingredient appears in the Archived Ingredients view
    Given "Old Yeast" has been deactivated
    When the Owner opens the "Archived Ingredients" view
    Then "Old Yeast" is listed there
    """
    res = client.post("/api/v1/ingredients", json={"name": "Old Yeast B", "base_unit": "GRAM", "purchase_quantity_in_base_unit": 100.0, "purchase_price": 2.00})
    ing_id = res.json()["id"]
    
    client.delete(f"/api/v1/ingredients/{ing_id}")
    
    # Archived list view
    archived_res = client.get("/api/v1/ingredients/archived")
    assert archived_res.status_code == 200
    
    archived = archived_res.json()
    names = [item["name"] for item in archived]
    assert "Old Yeast B" in names


def test_restore_soft_deleted_ingredient(client):
    """
    Scenario: Restore a previously deactivated ingredient
    Given "Old Yeast" is in the Archived Ingredients view
    When the Owner clicks "Restore" on "Old Yeast"
    Then is_active is set to true
    And "Old Yeast" reappears in the active ingredient catalog
    """
    res = client.post("/api/v1/ingredients", json={"name": "Old Yeast C", "base_unit": "GRAM", "purchase_quantity_in_base_unit": 100.0, "purchase_price": 2.00})
    ing_id = res.json()["id"]
    
    # Deactivate
    client.delete(f"/api/v1/ingredients/{ing_id}")
    
    # Restore
    restore_res = client.post(f"/api/v1/ingredients/{ing_id}/restore")
    assert restore_res.status_code == 200
    assert restore_res.json()["is_active"] is True
    
    # Verify in active catalog
    catalog_res = client.get("/api/v1/ingredients")
    names = [item["name"] for item in (catalog_res.json().get("items", catalog_res.json()) if isinstance(catalog_res.json(), dict) else catalog_res.json())]
    assert "Old Yeast C" in names


def test_soft_delete_used_in_recipes_warning(client):
    """
    Scenario: Warning shown when deactivating an ingredient used in active recipes
    Given an active ingredient "Butter" is used in 2 active recipes
    When the Owner attempts to deactivate "Butter"
    Then a warning is shown (or API returns dependencies)
    """
    ing_res = client.post("/api/v1/ingredients", json={"name": "Butter Soft Delete", "base_unit": "GRAM", "purchase_quantity_in_base_unit": 1000.0, "purchase_price": 5.00})
    ing_id = ing_res.json()["id"]
    
    labor_res = client.post("/api/v1/labor-rates", json={"rate_name": "Owner Rate", "cost_per_hour": 12.00})
    labor_id = labor_res.json()["id"]
    
    # Create 2 active recipes using the ingredient
    for i in range(2):
        recipe_res = client.post("/api/v1/recipes", json={
            "recipe_name": f"Recipe With Butter SD {i}",
            "batch_size": 10,
            "yield_unit": "units",
            "production_time_minutes": 60.0,
            "energy_type": "NONE",
            "labor_rate_id": labor_id,
            "labor_hours": 1.0
        })
        recipe_id = recipe_res.json()["id"]
        
        # Add ingredient line
        client.post(f"/api/v1/recipes/{recipe_id}/ingredient-lines", json={
            "ingredient_id": ing_id,
            "quantity_in_base_unit": 50.0
        })
        
        # Make recipe active
        client.put(f"/api/v1/recipes/{recipe_id}/publish")
        
    # Attempting to deactivate should return info about affected recipes (like a 409 or response details)
    # The owner can confirm by sending `?confirm=true`
    del_res = client.delete(f"/api/v1/ingredients/{ing_id}")
    assert del_res.status_code == 409 or del_res.status_code == 200
    
    if del_res.status_code == 409:
        data = del_res.json()
        assert "used in 2 recipes" in data["detail"].lower()
        # Confirm deactivation
        del_res_confirmed = client.delete(f"/api/v1/ingredients/{ing_id}?confirm=true")
        assert del_res_confirmed.status_code in [200, 204]


def test_soft_deleted_excluded_from_recipe_search(client):
    """
    Scenario: Inactive ingredient is excluded from recipe ingredient search
    Given an ingredient "Old Yeast" is deactivated (is_active = false)
    When the Owner searches for ingredients to add to a recipe
    Then "Old Yeast" does not appear in the search results
    """
    res = client.post("/api/v1/ingredients", json={"name": "Old Yeast Search", "base_unit": "GRAM", "purchase_quantity_in_base_unit": 100.0, "purchase_price": 2.00})
    ing_id = res.json()["id"]
    
    # Deactivate
    client.delete(f"/api/v1/ingredients/{ing_id}?confirm=true")
    
    # Search active ingredients for a recipe
    search_res = client.get("/api/v1/ingredients?search=Old Yeast Search")
    assert search_res.status_code == 200
    
    results = search_res.json()
    names = [item["name"] for item in (results.get("items", results) if isinstance(results, dict) else results)]
    assert "Old Yeast Search" not in names


def test_hard_delete_rejected(client):
    """
    Scenario: Hard delete is rejected by the API
    Given an active ingredient "Vanilla Extract" exists
    When a DELETE request is sent to the API endpoint for that ingredient
    Then the system performs a soft delete (is_active = false)
    And the ingredient record remains in the database
    """
    res = client.post("/api/v1/ingredients", json={"name": "Vanilla Extract A", "base_unit": "MILLILITER", "purchase_quantity_in_base_unit": 100.0, "purchase_price": 10.00})
    ing_id = res.json()["id"]
    
    # Trigger DELETE endpoint
    del_res = client.delete(f"/api/v1/ingredients/{ing_id}")
    assert del_res.status_code in [200, 204]
    
    # Direct fetch by ID should still succeed, with is_active = False (proving soft delete)
    get_res = client.get(f"/api/v1/ingredients/{ing_id}")
    assert get_res.status_code == 200
    assert get_res.json()["is_active"] is False


# ==============================================================================
# US-RM-05 — Categorize Ingredients
# ==============================================================================

def test_assign_category_on_create(client):
    """
    Scenario: Assign a category when creating a new ingredient
    Given the category "Dairy" exists in the system
    When the Owner creates a new ingredient "Heavy Cream" and selects category "Dairy"
    Then the ingredient is saved with category "Dairy"
    And it appears when filtering the catalog by "Dairy"
    """
    # Create category
    cat_res = client.post("/api/v1/ingredient-categories", json={"name": "Dairy Category"})
    assert cat_res.status_code == 201
    cat_id = cat_res.json()["id"]
    
    # Create ingredient under category
    ing_payload = {
        "name": "Heavy Cream Category",
        "base_unit": "MILLILITER",
        "purchase_quantity_in_base_unit": 1000.0,
        "purchase_price": 4.50,
        "category_id": cat_id
    }
    ing_res = client.post("/api/v1/ingredients", json=ing_payload)
    assert ing_res.status_code == 201
    assert ing_res.json()["category_id"] == cat_id
    
    # Filter catalog
    filter_res = client.get(f"/api/v1/ingredients?category_id={cat_id}")
    assert filter_res.status_code == 200
    
    results = filter_res.json()
    names = [item["name"] for item in (results.get("items", results) if isinstance(results, dict) else results)]
    assert "Heavy Cream Category" in names


def test_create_new_category(client):
    """
    Scenario: Create a new category
    Given no category named "Sweeteners" exists
    When the Owner creates a new category named "Sweeteners"
    Then "Sweeteners" appears in the category dropdown list
    """
    # Create Sweeteners
    payload = {"name": "Sweeteners"}
    create_res = client.post("/api/v1/ingredient-categories", json=payload)
    assert create_res.status_code == 201
    assert create_res.json()["name"] == "Sweeteners"
    
    # List categories
    list_res = client.get("/api/v1/ingredient-categories")
    assert list_res.status_code == 200
    
    categories = list_res.json()
    names = [cat["name"] for cat in categories]
    assert "Sweeteners" in names


def test_rename_category(client):
    """
    Scenario: Rename an existing category
    Given the category "Grains" exists
    When the Owner renames "Grains" to "Flour & Grains"
    Then all ingredients previously assigned to "Grains" now show "Flour & Grains"
    """
    # Create category Grains
    cat_res = client.post("/api/v1/ingredient-categories", json={"name": "Grains"})
    cat_id = cat_res.json()["id"]
    
    # Create ingredient
    ing_res = client.post("/api/v1/ingredients", json={
        "name": "Spelt Grains Flour",
        "base_unit": "GRAM",
        "purchase_quantity_in_base_unit": 1000.0,
        "purchase_price": 2.80,
        "category_id": cat_id
    })
    ing_id = ing_res.json()["id"]
    
    # Rename category
    rename_res = client.put(f"/api/v1/ingredient-categories/{cat_id}", json={"name": "Flour & Grains"})
    assert rename_res.status_code == 200
    
    # Fetch category to confirm name
    get_cat = client.get(f"/api/v1/ingredient-categories/{cat_id}")
    assert get_cat.json()["name"] == "Flour & Grains"
    
    # Fetch ingredient - should reflect updated category details (either via FK relation or dynamically)
    get_ing = client.get(f"/api/v1/ingredients/{ing_id}")
    # If the response nests category details or returns category name:
    if "category" in get_ing.json() and isinstance(get_ing.json()["category"], dict):
        assert get_ing.json()["category"]["name"] == "Flour & Grains"


def test_delete_category_unused(client):
    """
    Scenario: Delete a category that has no active ingredients
    Given the category "Spices" has no active ingredients assigned to it
    When the Owner deletes the category "Spices"
    Then "Spices" is removed from the category list
    """
    # Create category "Spices"
    cat_res = client.post("/api/v1/ingredient-categories", json={"name": "Spices"})
    cat_id = cat_res.json()["id"]
    
    # Delete category
    del_res = client.delete(f"/api/v1/ingredient-categories/{cat_id}")
    assert del_res.status_code in [200, 204]
    
    # Verify removed
    list_res = client.get("/api/v1/ingredient-categories")
    categories = list_res.json()
    ids = [cat["id"] for cat in categories]
    assert cat_id not in ids


def test_delete_category_used_fails(client):
    """
    Scenario: Reject deletion of a category that has active ingredients
    Given the category "Dairy" has 3 active ingredients assigned to it
    When the Owner tries to delete the category "Dairy"
    Then the system returns an error: "Category cannot be deleted because it is assigned to active ingredients."
    And the category "Dairy" remains in the system
    """
    # Create category "Dairy Special"
    cat_res = client.post("/api/v1/ingredient-categories", json={"name": "Dairy Special"})
    cat_id = cat_res.json()["id"]
    
    # Create 3 active ingredients assigned to it
    for i in range(3):
        client.post("/api/v1/ingredients", json={
            "name": f"Dairy Ingredient {i}",
            "base_unit": "GRAM",
            "purchase_quantity_in_base_unit": 1000.0,
            "purchase_price": 2.00,
            "category_id": cat_id
        })
        
    # Attempt to delete category
    del_res = client.delete(f"/api/v1/ingredient-categories/{cat_id}")
    assert del_res.status_code == 400
    assert "cannot be deleted" in del_res.json()["detail"].lower()
    
    # Verify category remains
    get_cat = client.get(f"/api/v1/ingredient-categories/{cat_id}")
    assert get_cat.status_code == 200
    assert get_cat.json()["name"] == "Dairy Special"


def test_catalog_category_filtering(client):
    """
    Scenario: Filter catalog by category shows only matching ingredients
    Given the catalog has ingredients in "Dairy" and "Grains"
    When the Owner filters by "Dairy"
    Then only "Dairy" ingredients are shown in the list
    """
    # Create categories
    cat1 = client.post("/api/v1/ingredient-categories", json={"name": "Dairy Filter"}).json()
    cat2 = client.post("/api/v1/ingredient-categories", json={"name": "Grains Filter"}).json()
    
    # Create ingredients
    client.post("/api/v1/ingredients", json={"name": "Milk F", "base_unit": "MILLILITER", "purchase_quantity_in_base_unit": 1000.0, "purchase_price": 1.00, "category_id": cat1["id"]})
    client.post("/api/v1/ingredients", json={"name": "Flour F", "base_unit": "GRAM", "purchase_quantity_in_base_unit": 1000.0, "purchase_price": 1.00, "category_id": cat2["id"]})
    
    # Filter
    res = client.get(f"/api/v1/ingredients?category_id={cat1['id']}")
    assert res.status_code == 200
    
    results = res.json()
    names = [item["name"] for item in (results.get("items", results) if isinstance(results, dict) else results)]
    assert "Milk F" in names
    assert "Flour F" not in names
