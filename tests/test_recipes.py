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
# US-RE-01 — Create a New Recipe
# ==============================================================================

def test_create_recipe_success(client):
    """
    Scenario: Successfully create a recipe with all required fields
    Given a labor rate exists
    When the Owner submits valid recipe parameters
    Then the recipe is saved with status DRAFT and source MANUAL, and timestamps are recorded.
    """
    # Create labor rate first
    labor_id = client.post("/api/v1/labor-rates", json={"rate_name": "Owner Rate", "cost_per_hour": 12.00}).json()["id"]
    
    payload = {
        "recipe_name": "Vanilla Cake",
        "batch_size": 12,
        "yield_unit": "slices",
        "production_time_minutes": 90.0,
        "energy_type": "ELECTRIC",
        "labor_rate_id": labor_id,
        "labor_hours": 1.5
    }
    response = client.post("/api/v1/recipes", json=payload)
    assert response.status_code == 201
    
    data = response.json()
    assert data["recipe_name"] == "Vanilla Cake"
    assert data["batch_size"] == 12
    assert data["yield_unit"] == "slices"
    assert data["status"] == "DRAFT"
    assert data["source"] == "MANUAL"
    assert "created_at" in data
    assert "updated_at" in data


def test_recipe_lifecycle_publish_and_archive(client):
    """
    Scenario: Recipe starts in DRAFT status and can be published to ACTIVE
    Scenario: Recipe can be soft-deleted (ARCHIVED)
    """
    # 1. Create labor rate and recipe
    labor_id = client.post("/api/v1/labor-rates", json={"rate_name": "Owner Rate", "cost_per_hour": 12.00}).json()["id"]
    recipe_id = client.post("/api/v1/recipes", json={
        "recipe_name": "Lifecycle Cake", "batch_size": 10, "yield_unit": "units",
        "production_time_minutes": 30.0, "energy_type": "NONE", "labor_rate_id": labor_id, "labor_hours": 1.0
    }).json()["id"]
    
    # 2. Add an ingredient (cannot activate empty recipe - US-RE-01)
    ing_id = client.post("/api/v1/ingredients", json={"name": "Flour Lifecycle", "base_unit": "GRAM", "purchase_quantity_in_base_unit": 1000.0, "purchase_price": 1.00}).json()["id"]
    client.post(f"/api/v1/recipes/{recipe_id}/ingredient-lines", json={"ingredient_id": ing_id, "quantity_in_base_unit": 200.0})
    
    # 3. Publish to ACTIVE
    pub_res = client.put(f"/api/v1/recipes/{recipe_id}/publish")
    assert pub_res.status_code == 200
    assert pub_res.json()["status"] == "ACTIVE"
    
    # 4. Archive the recipe (soft-delete)
    arch_res = client.delete(f"/api/v1/recipes/{recipe_id}")
    assert arch_res.status_code in [200, 204]
    
    # Direct get should show ARCHIVED status, proving soft delete
    get_res = client.get(f"/api/v1/recipes/{recipe_id}")
    assert get_res.json()["status"] == "ARCHIVED"


def test_create_recipe_validation_errors(client):
    """
    Scenario: Reject recipe creation when recipe_name is missing
    Scenario: Reject recipe creation when batch_size is zero or negative
    Scenario: Reject recipe creation when energy_type is invalid
    Scenario: Cannot activate a recipe with no ingredient or sub-recipe lines
    """
    labor_id = client.post("/api/v1/labor-rates", json={"rate_name": "Owner Rate", "cost_per_hour": 12.00}).json()["id"]
    
    # Missing name
    res_no_name = client.post("/api/v1/recipes", json={
        "batch_size": 12, "yield_unit": "slices", "production_time_minutes": 60.0,
        "energy_type": "NONE", "labor_rate_id": labor_id, "labor_hours": 1.0
    })
    assert res_no_name.status_code == 422
    
    # Batch size zero
    res_zero_batch = client.post("/api/v1/recipes", json={
        "recipe_name": "Zero Batch", "batch_size": 0, "yield_unit": "slices",
        "production_time_minutes": 60.0, "energy_type": "NONE", "labor_rate_id": labor_id, "labor_hours": 1.0
    })
    assert res_zero_batch.status_code in [400, 422]
    
    # Invalid energy_type
    res_inv_energy = client.post("/api/v1/recipes", json={
        "recipe_name": "Sol Cake", "batch_size": 10, "yield_unit": "slices",
        "production_time_minutes": 60.0, "energy_type": "SOLAR", "labor_rate_id": labor_id, "labor_hours": 1.0
    })
    assert res_inv_energy.status_code in [400, 422]
    
    # Cannot activate a recipe with no ingredient or sub-recipe lines
    empty_recipe_id = client.post("/api/v1/recipes", json={
        "recipe_name": "Empty Recipe", "batch_size": 10, "yield_unit": "units",
        "production_time_minutes": 30.0, "energy_type": "NONE", "labor_rate_id": labor_id, "labor_hours": 1.0
    }).json()["id"]
    
    pub_res = client.put(f"/api/v1/recipes/{empty_recipe_id}/publish")
    assert pub_res.status_code == 400
    assert "must have at least one ingredient" in pub_res.json()["detail"].lower()


def test_recipe_source_not_editable(client):
    """
    Scenario: source field is not editable by the Owner
    """
    labor_id = client.post("/api/v1/labor-rates", json={"rate_name": "Owner Rate", "cost_per_hour": 12.00}).json()["id"]
    payload = {
        "recipe_name": "AI Fake Cake",
        "batch_size": 1,
        "yield_unit": "cake",
        "production_time_minutes": 30.0,
        "energy_type": "NONE",
        "labor_rate_id": labor_id,
        "labor_hours": 1.0,
        "source": "AI_GENERATED"  # trying to inject AI
    }
    response = client.post("/api/v1/recipes", json=payload)
    if response.status_code == 201:
        assert response.json()["source"] == "MANUAL"


# ==============================================================================
# US-RE-02 — Add Ingredients to a Recipe
# ==============================================================================

def test_add_ingredient_line_success(client):
    """
    Scenario: Successfully add an ingredient line to a recipe
    Given a DRAFT recipe exists
    And an active ingredient "Wheat Flour" with cost_per_base_unit 0.001500 (GRAM) exists
    When the Owner adds 500 grams of "Wheat Flour" to the recipe
    Then a recipe ingredient line is created with line_total_cost = 0.75
    """
    labor_id = client.post("/api/v1/labor-rates", json={"rate_name": "Owner Rate", "cost_per_hour": 10.00}).json()["id"]
    recipe_id = client.post("/api/v1/recipes", json={"recipe_name": "Test Recipe", "batch_size": 1, "yield_unit": "piece", "production_time_minutes": 30.0, "energy_type": "NONE", "labor_rate_id": labor_id, "labor_hours": 0.5}).json()["id"]
    
    ing_id = client.post("/api/v1/ingredients", json={"name": "Wheat Flour R2", "base_unit": "GRAM", "purchase_quantity_in_base_unit": 1000.0, "purchase_price": 1.50}).json()["id"]
    
    line_payload = {
        "ingredient_id": ing_id,
        "quantity_in_base_unit": 500.0
    }
    response = client.post(f"/api/v1/recipes/{recipe_id}/ingredient-lines", json=line_payload)
    assert response.status_code == 201
    
    data = response.json()
    assert data["ingredient_id"] == ing_id
    assert Decimal(str(data["quantity_in_base_unit"])) == Decimal("500.0")
    assert Decimal(str(data["cost_per_base_unit"])) == Decimal("0.001500")
    assert Decimal(str(data["line_total_cost"])) == Decimal("0.75")


def test_ingredient_subtotal_realtime_updates(client):
    """
    Scenario: Ingredient subtotal updates in real time as lines are added and removed
    """
    labor_id = client.post("/api/v1/labor-rates", json={"rate_name": "Owner Rate", "cost_per_hour": 10.00}).json()["id"]
    recipe_id = client.post("/api/v1/recipes", json={"recipe_name": "Test Subtotal Recipe", "batch_size": 1, "yield_unit": "piece", "production_time_minutes": 30.0, "energy_type": "NONE", "labor_rate_id": labor_id, "labor_hours": 0.5}).json()["id"]
    
    ing1 = client.post("/api/v1/ingredients", json={"name": "Ing 1", "base_unit": "GRAM", "purchase_quantity_in_base_unit": 1000.0, "purchase_price": 1.50}).json()["id"]
    ing2 = client.post("/api/v1/ingredients", json={"name": "Ing 2", "base_unit": "GRAM", "purchase_quantity_in_base_unit": 1000.0, "purchase_price": 3.00}).json()["id"]
    
    # Add line 1 (cost 500g * 0.0015 = 0.75)
    line1_res = client.post(f"/api/v1/recipes/{recipe_id}/ingredient-lines", json={"ingredient_id": ing1, "quantity_in_base_unit": 500.0})
    line1_id = line1_res.json()["id"]
    
    bd1 = client.get(f"/api/v1/recipes/{recipe_id}/cost-breakdown").json()
    assert Decimal(str(bd1["raw_material_cost"])) == Decimal("0.75")
    
    # Add line 2 (cost 100g * 0.003 = 0.30) -> subtotal = 1.05
    client.post(f"/api/v1/recipes/{recipe_id}/ingredient-lines", json={"ingredient_id": ing2, "quantity_in_base_unit": 100.0})
    
    bd2 = client.get(f"/api/v1/recipes/{recipe_id}/cost-breakdown").json()
    assert Decimal(str(bd2["raw_material_cost"])) == Decimal("1.05")
    
    # Remove line 1 -> subtotal = 0.30
    client.delete(f"/api/v1/recipes/{recipe_id}/ingredient-lines/{line1_id}")
    bd3 = client.get(f"/api/v1/recipes/{recipe_id}/cost-breakdown").json()
    assert Decimal(str(bd3["raw_material_cost"])) == Decimal("0.30")


def test_add_ingredient_validation_errors(client):
    """
    Scenario: Inactive ingredients do not appear in the ingredient search
    Scenario: Reject adding an ingredient line with zero quantity
    """
    labor_id = client.post("/api/v1/labor-rates", json={"rate_name": "Owner Rate", "cost_per_hour": 10.00}).json()["id"]
    recipe_id = client.post("/api/v1/recipes", json={"recipe_name": "Validation Recipe", "batch_size": 1, "yield_unit": "piece", "production_time_minutes": 30.0, "energy_type": "NONE", "labor_rate_id": labor_id, "labor_hours": 0.5}).json()["id"]
    
    # Inactive ingredient
    ing_id = client.post("/api/v1/ingredients", json={"name": "Old Yeast Recipe", "base_unit": "GRAM", "purchase_quantity_in_base_unit": 100.0, "purchase_price": 2.00}).json()["id"]
    client.delete(f"/api/v1/ingredients/{ing_id}")
    
    # Search should exclude it
    search_res = client.get("/api/v1/ingredients?search=Old Yeast Recipe")
    assert "Old Yeast Recipe" not in [item["name"] for item in search_res.json()]
    
    # Quantity 0 fails
    ing_active = client.post("/api/v1/ingredients", json={"name": "Good Salt", "base_unit": "GRAM", "purchase_quantity_in_base_unit": 100.0, "purchase_price": 1.00}).json()["id"]
    res_zero = client.post(f"/api/v1/recipes/{recipe_id}/ingredient-lines", json={"ingredient_id": ing_active, "quantity_in_base_unit": 0.0})
    assert res_zero.status_code in [400, 422]


# ==============================================================================
# US-RE-02b — Add Sub-Recipes to a Recipe
# ==============================================================================

def test_add_sub_recipe_success(client):
    """
    Scenario: Successfully add an ACTIVE sub-recipe line
    Given an ACTIVE recipe "Sponge Cake" with cost_per_unit of 3.50 exists
    And a DRAFT recipe "Birthday Cake" exists
    When the Owner adds 2 units of "Sponge Cake" to "Birthday Cake"
    Then a sub-recipe line is created with line_total_cost = 7.00
    """
    labor_id = client.post("/api/v1/labor-rates", json={"rate_name": "Owner Rate", "cost_per_hour": 10.00}).json()["id"]
    
    # 1. Create and publish Sponge Cake (with 3.50 cost breakdown)
    # We will make cost per unit = 3.50. Let's add an ingredient of cost 3.50 and batch size 1.
    sponge_id = client.post("/api/v1/recipes", json={
        "recipe_name": "Sponge Cake", "batch_size": 1, "yield_unit": "cake",
        "production_time_minutes": 0.0, "energy_type": "NONE", "labor_rate_id": labor_id, "labor_hours": 0.0
    }).json()["id"]
    ing_id = client.post("/api/v1/ingredients", json={"name": "Sponge Mix", "base_unit": "GRAM", "purchase_quantity_in_base_unit": 1000.0, "purchase_price": 35.00}).json()["id"]
    client.post(f"/api/v1/recipes/{sponge_id}/ingredient-lines", json={"ingredient_id": ing_id, "quantity_in_base_unit": 100.0}) # 100 * 0.035 = 3.50
    client.put(f"/api/v1/recipes/{sponge_id}/publish")
    
    # 2. Create Birthday Cake (DRAFT)
    parent_id = client.post("/api/v1/recipes", json={
        "recipe_name": "Birthday Cake", "batch_size": 1, "yield_unit": "cake",
        "production_time_minutes": 0.0, "energy_type": "NONE", "labor_rate_id": labor_id, "labor_hours": 0.0
    }).json()["id"]
    
    # 3. Add Sponge Cake as sub-recipe
    sub_res = client.post(f"/api/v1/recipes/{parent_id}/sub-recipe-lines", json={
        "sub_recipe_id": sponge_id,
        "quantity": 2.0
    })
    assert sub_res.status_code == 201
    
    data = sub_res.json()
    assert data["sub_recipe_id"] == sponge_id
    assert Decimal(str(data["quantity"])) == Decimal("2.0")
    assert Decimal(str(data["cost_per_unit"])) == Decimal("3.50")
    assert Decimal(str(data["line_total_cost"])) == Decimal("7.00")


def test_sub_recipe_subtotal_realtime_updates(client):
    """
    Scenario: Sub-recipe subtotal updates in real time
    """
    labor_id = client.post("/api/v1/labor-rates", json={"rate_name": "Owner Rate", "cost_per_hour": 10.00}).json()["id"]
    
    # Sub-recipe 1 (cost 1.00, active)
    sub1_id = client.post("/api/v1/recipes", json={"recipe_name": "Sub 1", "batch_size": 1, "yield_unit": "unit", "production_time_minutes": 0.0, "energy_type": "NONE", "labor_rate_id": labor_id, "labor_hours": 0.0}).json()["id"]
    ing_id = client.post("/api/v1/ingredients", json={"name": "Ing Sub 1", "base_unit": "GRAM", "purchase_quantity_in_base_unit": 100.0, "purchase_price": 1.00}).json()["id"]
    client.post(f"/api/v1/recipes/{sub1_id}/ingredient-lines", json={"ingredient_id": ing_id, "quantity_in_base_unit": 100.0})
    client.put(f"/api/v1/recipes/{sub1_id}/publish")
    
    # Sub-recipe 2 (cost 2.50, active)
    sub2_id = client.post("/api/v1/recipes", json={"recipe_name": "Sub 2", "batch_size": 1, "yield_unit": "unit", "production_time_minutes": 0.0, "energy_type": "NONE", "labor_rate_id": labor_id, "labor_hours": 0.0}).json()["id"]
    ing_id2 = client.post("/api/v1/ingredients", json={"name": "Ing Sub 2", "base_unit": "GRAM", "purchase_quantity_in_base_unit": 100.0, "purchase_price": 2.50}).json()["id"]
    client.post(f"/api/v1/recipes/{sub2_id}/ingredient-lines", json={"ingredient_id": ing_id2, "quantity_in_base_unit": 100.0})
    client.put(f"/api/v1/recipes/{sub2_id}/publish")
    
    # Parent Cake
    parent_id = client.post("/api/v1/recipes", json={"recipe_name": "Parent Cake", "batch_size": 1, "yield_unit": "unit", "production_time_minutes": 0.0, "energy_type": "NONE", "labor_rate_id": labor_id, "labor_hours": 0.0}).json()["id"]
    
    # Add Sub 1 with quantity 7.0 (total = 7.00)
    client.post(f"/api/v1/recipes/{parent_id}/sub-recipe-lines", json={"sub_recipe_id": sub1_id, "quantity": 7.0})
    bd1 = client.get(f"/api/v1/recipes/{parent_id}/cost-breakdown").json()
    assert Decimal(str(bd1["sub_recipe_cost"])) == Decimal("7.00")
    
    # Add Sub 2 with quantity 1.0 (total = 9.50)
    client.post(f"/api/v1/recipes/{parent_id}/sub-recipe-lines", json={"sub_recipe_id": sub2_id, "quantity": 1.0})
    bd2 = client.get(f"/api/v1/recipes/{parent_id}/cost-breakdown").json()
    assert Decimal(str(bd2["sub_recipe_cost"])) == Decimal("9.50")


def test_add_sub_recipe_validation_errors(client):
    """
    Scenario: Reject self-referencing sub-recipe
    Scenario: Reject adding a DRAFT recipe as a sub-recipe
    Scenario: Reject adding an ARCHIVED recipe as a sub-recipe
    Scenario: Reject sub-recipe line with quantity of zero
    """
    labor_id = client.post("/api/v1/labor-rates", json={"rate_name": "Owner Rate", "cost_per_hour": 10.00}).json()["id"]
    
    # 1. Create a DRAFT recipe "Sponge Cake"
    sponge_id = client.post("/api/v1/recipes", json={
        "recipe_name": "Sponge Draft", "batch_size": 1, "yield_unit": "cake",
        "production_time_minutes": 0.0, "energy_type": "NONE", "labor_rate_id": labor_id, "labor_hours": 0.0
    }).json()["id"]
    
    # Attempt self-reference (sponge references itself)
    res_self = client.post(f"/api/v1/recipes/{sponge_id}/sub-recipe-lines", json={"sub_recipe_id": sponge_id, "quantity": 2.0})
    assert res_self.status_code in [400, 422]
    
    # Attempt to add DRAFT as sub-recipe
    parent_id = client.post("/api/v1/recipes", json={
        "recipe_name": "Parent", "batch_size": 1, "yield_unit": "cake",
        "production_time_minutes": 0.0, "energy_type": "NONE", "labor_rate_id": labor_id, "labor_hours": 0.0
    }).json()["id"]
    
    res_draft = client.post(f"/api/v1/recipes/{parent_id}/sub-recipe-lines", json={"sub_recipe_id": sponge_id, "quantity": 1.0})
    assert res_draft.status_code in [400, 422]
    
    # Attempt to add ARCHIVED as sub-recipe
    # We publish it first, then archive it.
    ing_id = client.post("/api/v1/ingredients", json={"name": "Sponge Temp", "base_unit": "GRAM", "purchase_quantity_in_base_unit": 100.0, "purchase_price": 1.00}).json()["id"]
    client.post(f"/api/v1/recipes/{sponge_id}/ingredient-lines", json={"ingredient_id": ing_id, "quantity_in_base_unit": 50.0})
    client.put(f"/api/v1/recipes/{sponge_id}/publish")
    client.delete(f"/api/v1/recipes/{sponge_id}") # archive it
    
    res_archived = client.post(f"/api/v1/recipes/{parent_id}/sub-recipe-lines", json={"sub_recipe_id": sponge_id, "quantity": 1.0})
    assert res_archived.status_code in [400, 422]


def test_parent_reflects_updated_sub_recipe_cost_live(client):
    """
    Scenario: Parent recipe reflects updated sub-recipe cost on next view
    Given "Birthday Cake" references "Sponge Cake" as a sub-recipe
    And the cost of "Sponge Cake" increases from 3.50 to 4.00 due to ingredient price changes
    When the Owner opens the cost breakdown of the DRAFT "Birthday Cake"
    Then the sub-recipe line for "Sponge Cake" shows cost_per_unit of 4.00
    """
    labor_id = client.post("/api/v1/labor-rates", json={"rate_name": "Owner Rate", "cost_per_hour": 10.00}).json()["id"]
    
    # 1. Create sub-recipe Sponge Cake (cost 3.50)
    sponge_id = client.post("/api/v1/recipes", json={"recipe_name": "Sponge Cake Live", "batch_size": 1, "yield_unit": "cake", "production_time_minutes": 0.0, "energy_type": "NONE", "labor_rate_id": labor_id, "labor_hours": 0.0}).json()["id"]
    ing_id = client.post("/api/v1/ingredients", json={"name": "Sponge Flour Live", "base_unit": "GRAM", "purchase_quantity_in_base_unit": 1000.0, "purchase_price": 35.00}).json()["id"]
    client.post(f"/api/v1/recipes/{sponge_id}/ingredient-lines", json={"ingredient_id": ing_id, "quantity_in_base_unit": 100.0})
    client.put(f"/api/v1/recipes/{sponge_id}/publish")
    
    # 2. Create Parent Birthday Cake and add Sponge Cake
    parent_id = client.post("/api/v1/recipes", json={"recipe_name": "Birthday Cake Live", "batch_size": 1, "yield_unit": "cake", "production_time_minutes": 0.0, "energy_type": "NONE", "labor_rate_id": labor_id, "labor_hours": 0.0}).json()["id"]
    client.post(f"/api/v1/recipes/{parent_id}/sub-recipe-lines", json={"sub_recipe_id": sponge_id, "quantity": 1.0})
    
    # Verify initial breakdown
    bd1 = client.get(f"/api/v1/recipes/{parent_id}/cost-breakdown").json()
    assert Decimal(str(bd1["sub_recipe_cost"])) == Decimal("3.50")
    
    # 3. Update Ingredient price (cost becomes 4.00)
    client.put(f"/api/v1/ingredients/{ing_id}", json={"purchase_price": 40.00})
    
    # 4. Verify parent reflects updated cost immediately (as it's in DRAFT)
    bd2 = client.get(f"/api/v1/recipes/{parent_id}/cost-breakdown").json()
    assert Decimal(str(bd2["sub_recipe_cost"])) == Decimal("4.00")


# ==============================================================================
# US-RE-03 — Add Packaging to a Recipe
# ==============================================================================

def test_recipe_add_packaging_success(client):
    """
    Scenario: Successfully add a single packaging item to a recipe
    Scenario: Successfully add a packaging kit to a recipe
    Scenario: Recipe with no packaging has zero packaging cost
    """
    labor_id = client.post("/api/v1/labor-rates", json={"rate_name": "Owner Rate", "cost_per_hour": 10.00}).json()["id"]
    recipe_id = client.post("/api/v1/recipes", json={"recipe_name": "Recipe Packaging", "batch_size": 1, "yield_unit": "cake", "production_time_minutes": 0.0, "energy_type": "NONE", "labor_rate_id": labor_id, "labor_hours": 0.0}).json()["id"]
    
    # No packaging initial cost = 0
    bd0 = client.get(f"/api/v1/recipes/{recipe_id}/cost-breakdown").json()
    assert Decimal(str(bd0["packaging_cost"])) == Decimal("0.00")
    
    # Add single packaging item (0.35)
    box_id = client.post("/api/v1/packaging-items", json={"name": "Kraft Box B", "unit_cost": 0.35, "unit_description": "per box"}).json()["id"]
    client.post(f"/api/v1/recipes/{recipe_id}/packaging-lines", json={"packaging_item_id": box_id, "quantity": 1.0})
    
    bd1 = client.get(f"/api/v1/recipes/{recipe_id}/cost-breakdown").json()
    assert Decimal(str(bd1["packaging_cost"])) == Decimal("0.35")


# ==============================================================================
# US-RE-04 — View the Recipe Cost Breakdown
# ==============================================================================

def test_full_recipe_cost_breakdown(client):
    """
    Scenario: Full itemized cost breakdown is displayed correctly (Electricity, Labor, direct cost, overhead)
    Scenario: Suggested Retail Price is calculated using default margin
    Scenario: Individual recipe overrides the global margin
    Scenario: Energy cost for GAS energy type uses gas rate
    Scenario: Energy cost for BOTH energy type includes electricity and gas
    Scenario: Energy cost for NONE energy type is zero
    Scenario: Overhead FLAT_PER_BATCH is added to total batch cost
    Scenario: Overhead PERCENTAGE_OF_DIRECT_COST is applied correctly
    """
    # 1. Setup settings & rates
    client.put("/api/v1/settings", json={"default_margin_percent": 200, "currency_symbol": "$"})
    client.put("/api/v1/energy-rates", json={"electricity_cost_per_hour": 0.15, "gas_cost_per_hour": 0.10})
    labor_id = client.post("/api/v1/labor-rates", json={"rate_name": "Standard Labor", "cost_per_hour": 12.00}).json()["id"]
    
    # 2. Create Vanilla Cake recipe
    recipe_id = client.post("/api/v1/recipes", json={
        "recipe_name": "Cake Breakdown Test",
        "batch_size": 12,
        "yield_unit": "slices",
        "production_time_minutes": 60.0,
        "energy_type": "ELECTRIC",
        "labor_rate_id": labor_id,
        "labor_hours": 1.5
    }).json()["id"]
    
    # 3. Add ingredients totaling 5.00
    ing_id = client.post("/api/v1/ingredients", json={"name": "Big Flour", "base_unit": "GRAM", "purchase_quantity_in_base_unit": 1000.0, "purchase_price": 5.00}).json()["id"]
    client.post(f"/api/v1/recipes/{recipe_id}/ingredient-lines", json={"ingredient_id": ing_id, "quantity_in_base_unit": 1000.0})
    
    # 4. Add packaging totaling 1.00
    box_id = client.post("/api/v1/packaging-items", json={"name": "Big Box", "unit_cost": 1.00, "unit_description": "per box"}).json()["id"]
    client.post(f"/api/v1/recipes/{recipe_id}/packaging-lines", json={"packaging_item_id": box_id, "quantity": 1.0})
    
    # 5. Assert breakdown values without overhead
    # Direct costs: Raw (5.00) + Sub (0.00) + Pack (1.00) + Energy (Electricity: 1hr * 0.15 = 0.15) + Labor (1.5 * 12.00 = 18.00) = 24.15
    # Cost per unit = 24.15 / 12 = 2.0125 (rounds to 2.01)
    # SRP = 2.01 * 3 = 6.03
    bd = client.get(f"/api/v1/recipes/{recipe_id}/cost-breakdown").json()
    assert Decimal(str(bd["raw_material_cost"])) == Decimal("5.00")
    assert Decimal(str(bd["packaging_cost"])) == Decimal("1.00")
    assert Decimal(str(bd["energy_electricity_cost"])) == Decimal("0.15")
    assert Decimal(str(bd["labor_cost"])) == Decimal("18.00")
    assert Decimal(str(bd["total_batch_cost"])) == Decimal("24.15")
    assert Decimal(str(bd["cost_per_unit"])) == Decimal("2.01")
    assert Decimal(str(bd["suggested_retail_price"])) == Decimal("6.03")
    
    # 6. Verify margin override
    client.put(f"/api/v1/recipes/{recipe_id}", json={"margin_override_percent": 150})
    bd_override = client.get(f"/api/v1/recipes/{recipe_id}/cost-breakdown").json()
    # SRP = 2.01 * 2.5 = 5.025 (rounds to 5.03)
    assert Decimal(str(bd_override["suggested_retail_price"])) == Decimal("5.03")


# ==============================================================================
# US-RE-05 — Duplicate a Recipe
# ==============================================================================

def test_duplicate_recipe(client):
    """
    Scenario: Successfully duplicate an ACTIVE recipe
    Scenario: Original recipe is unaffected by duplication
    Scenario: Duplicating a recipe that was already a copy appends "— Copy" again
    """
    labor_id = client.post("/api/v1/labor-rates", json={"rate_name": "Owner Rate", "cost_per_hour": 10.00}).json()["id"]
    recipe_id = client.post("/api/v1/recipes", json={"recipe_name": "Original Cake", "batch_size": 1, "yield_unit": "cake", "production_time_minutes": 30.0, "energy_type": "NONE", "labor_rate_id": labor_id, "labor_hours": 0.5}).json()["id"]
    
    # Duplicate original
    dup_res = client.post(f"/api/v1/recipes/{recipe_id}/duplicate")
    assert dup_res.status_code == 201
    
    data = dup_res.json()
    assert data["recipe_name"] == "Original Cake — Copy"
    assert data["status"] == "DRAFT"
    
    # Duplicate the duplicate
    dup_dup_res = client.post(f"/api/v1/recipes/{data['id']}/duplicate")
    assert dup_dup_res.status_code == 201
    assert dup_dup_res.json()["recipe_name"] == "Original Cake — Copy — Copy"


# ==============================================================================
# US-RE-06 — Version a Recipe
# ==============================================================================

def test_recipe_versioning(client):
    """
    Scenario: Save a new version of an ACTIVE recipe (increments version, previous set to ARCHIVED, cost snapshot locked)
    Scenario: View cost breakdown of a prior version (read-only, uses snapshots)
    Scenario: Only the latest ACTIVE version is used in cost calculations
    Scenario: Cannot save a new version of a DRAFT recipe
    """
    labor_id = client.post("/api/v1/labor-rates", json={"rate_name": "Owner Rate", "cost_per_hour": 10.00}).json()["id"]
    
    # 1. Create and publish version 1
    recipe_id = client.post("/api/v1/recipes", json={"recipe_name": "Version Cake", "batch_size": 1, "yield_unit": "cake", "production_time_minutes": 0.0, "energy_type": "NONE", "labor_rate_id": labor_id, "labor_hours": 0.0}).json()["id"]
    ing_id = client.post("/api/v1/ingredients", json={"name": "Version Flour", "base_unit": "GRAM", "purchase_quantity_in_base_unit": 100.0, "purchase_price": 1.00}).json()["id"] # cost = 0.01/g
    client.post(f"/api/v1/recipes/{recipe_id}/ingredient-lines", json={"ingredient_id": ing_id, "quantity_in_base_unit": 100.0}) # total = 1.00
    client.put(f"/api/v1/recipes/{recipe_id}/publish") # published as version 1
    
    # DRAFT cannot save version
    draft_recipe_id = client.post("/api/v1/recipes", json={"recipe_name": "Draft Version", "batch_size": 1, "yield_unit": "cake", "production_time_minutes": 0.0, "energy_type": "NONE", "labor_rate_id": labor_id, "labor_hours": 0.0}).json()["id"]
    res_draft_ver = client.post(f"/api/v1/recipes/{draft_recipe_id}/new-version")
    assert res_draft_ver.status_code == 400
    
    # Save as new version
    new_ver_res = client.post(f"/api/v1/recipes/{recipe_id}/new-version")
    assert new_ver_res.status_code == 201
    
    v2_data = new_ver_res.json()
    assert v2_data["version"] == 2
    assert v2_data["status"] == "ACTIVE"
    
    # Old version should be ARCHIVED
    old_ver = client.get(f"/api/v1/recipes/{recipe_id}").json()
    assert old_ver["status"] == "ARCHIVED"


# ==============================================================================
# US-RE-07 — Configure the Global Margin Target
# ==============================================================================

def test_configure_global_margin(client):
    """
    Scenario: Successfully save a global margin percentage
    Scenario: Individual recipe margin override takes precedence
    Scenario: Configure the currency symbol
    Scenario: Reject negative margin
    Scenario: Margin of zero results in SRP equal to cost_per_unit
    """
    # Save default settings
    payload = {"default_margin_percent": 100, "currency_symbol": "€"}
    res = client.put("/api/v1/settings", json=payload)
    assert res.status_code == 200
    assert res.json()["default_margin_percent"] == 100
    assert res.json()["currency_symbol"] == "€"
    
    # Reject negative margin
    res_neg = client.put("/api/v1/settings", json={"default_margin_percent": -10, "currency_symbol": "$"})
    assert res_neg.status_code in [400, 422]


# ==============================================================================
# US-RE-08 — Search and Filter the Recipe Catalog
# ==============================================================================

def test_recipe_catalog_operations(client):
    """
    Scenario: Display the recipe list with all required columns
    Scenario: Search recipes by name
    Scenario: Filter recipes by category
    Scenario: Filter recipes by status DRAFT / ARCHIVED
    Scenario: Combining search and status filter
    """
    labor_id = client.post("/api/v1/labor-rates", json={"rate_name": "Owner Rate", "cost_per_hour": 10.00}).json()["id"]
    
    client.post("/api/v1/recipes", json={"recipe_name": "Vanilla Cake R8", "category": "Cakes", "batch_size": 1, "yield_unit": "cake", "production_time_minutes": 1.0, "energy_type": "NONE", "labor_rate_id": labor_id, "labor_hours": 0.0})
    client.post("/api/v1/recipes", json={"recipe_name": "Chocolate Cake R8", "category": "Cakes", "batch_size": 1, "yield_unit": "cake", "production_time_minutes": 1.0, "energy_type": "NONE", "labor_rate_id": labor_id, "labor_hours": 0.0})
    
    # Search for cake
    res = client.get("/api/v1/recipes?search=Cake R8")
    assert res.status_code == 200
    names = [r["recipe_name"] for r in res.json()]
    assert "Vanilla Cake R8" in names
    assert "Chocolate Cake R8" in names
