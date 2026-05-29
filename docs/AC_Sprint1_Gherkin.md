# GastroManager — Sprint 1 Acceptance Criteria (Gherkin)

> **Format**: Strict Given / When / Then (Gherkin BDD syntax)
> **Coverage**: Happy path + edge/validation cases per story
> **Target**: Python `pytest` + `behave` / `pytest-bdd` translation

---

## MODULE 1 — Raw Materials (Ingredients)

---

### US-RM-01 — Add a New Ingredient

```gherkin
Feature: Add a New Ingredient
  As an Owner
  I want to add a new ingredient to the system
  So that I have a reliable cost-per-base-unit reference for recipe building

  # ── Happy Path ─────────────────────────────────────────────────────────────

  Scenario: Successfully add a solid ingredient (GRAM)
    Given the Owner is on the "Add Ingredient" form
    When the Owner submits the following data:
      | Field                          | Value        |
      | name                           | Wheat Flour  |
      | base_unit                      | GRAM         |
      | purchase_quantity_in_base_unit | 1000         |
      | purchase_price                 | 1.50         |
    Then the system saves the ingredient with status active
    And the system auto-calculates cost_per_base_unit as 0.001500
    And the system sets price_source to "MANUAL"
    And the system records created_at and updated_at timestamps

  Scenario: Successfully add a liquid ingredient (MILLILITER)
    Given the Owner is on the "Add Ingredient" form
    When the Owner submits the following data:
      | Field                          | Value         |
      | name                           | Whole Milk    |
      | base_unit                      | MILLILITER    |
      | purchase_quantity_in_base_unit | 1000          |
      | purchase_price                 | 0.90          |
    Then the system saves the ingredient with status active
    And the system auto-calculates cost_per_base_unit as 0.000900
    And the system sets price_source to "MANUAL"

  Scenario: Successfully add an ingredient with optional fields
    Given the Owner is on the "Add Ingredient" form
    When the Owner submits valid required fields plus:
      | Field    | Value          |
      | category | Dairy          |
      | notes    | Full-fat only  |
    Then the ingredient is saved with the provided category and notes

  # ── Edge Cases / Validation Errors ─────────────────────────────────────────

  Scenario: Reject submission when ingredient name is missing
    Given the Owner is on the "Add Ingredient" form
    When the Owner submits the form without a name
    Then the system returns a validation error: "name is required"
    And no ingredient record is created

  Scenario: Reject submission when purchase_price is zero or negative
    Given the Owner is on the "Add Ingredient" form
    When the Owner submits a purchase_price of 0
    Then the system returns a validation error: "purchase_price must be greater than zero"
    And no ingredient record is created

  Scenario: Reject submission when purchase_quantity_in_base_unit is zero or negative
    Given the Owner is on the "Add Ingredient" form
    When the Owner submits a purchase_quantity_in_base_unit of 0
    Then the system returns a validation error: "purchase_quantity_in_base_unit must be greater than zero"
    And no ingredient record is created

  Scenario: Reject duplicate ingredient name (case-insensitive)
    Given an active ingredient named "Wheat Flour" already exists in the system
    When the Owner tries to add a new ingredient named "wheat flour"
    Then the system returns a validation error: "An ingredient with this name already exists"
    And no new ingredient record is created

  Scenario: Reject an invalid base_unit value
    Given the Owner is on the "Add Ingredient" form
    When the Owner submits a base_unit of "KILOGRAM"
    Then the system returns a validation error: "base_unit must be GRAM or MILLILITER"
    And no ingredient record is created

  Scenario: price_source field is not exposed or editable by the user
    Given the Owner is on the "Add Ingredient" form
    When the Owner inspects the available form fields
    Then the "price_source" field is not visible or editable in the UI
```

---

### US-RM-02 — View the Ingredient Catalog

```gherkin
Feature: View the Ingredient Catalog
  As an Owner
  I want to see a searchable and filterable list of all my ingredients
  So that I can quickly audit my input costs at any time

  # ── Happy Path ─────────────────────────────────────────────────────────────

  Scenario: Display all active ingredients with correct columns
    Given 5 active ingredients exist in the system
    When the Owner opens the Ingredient Catalog page
    Then the list displays the following columns for each ingredient:
      | name | category | base_unit | purchase_quantity_in_base_unit | purchase_price | cost_per_base_unit | last_updated |

  Scenario: Search ingredients by name
    Given the catalog contains ingredients "Wheat Flour", "Rice Flour", and "Whole Milk"
    When the Owner searches for "flour"
    Then the list shows "Wheat Flour" and "Rice Flour"
    And "Whole Milk" is not shown

  Scenario: Filter ingredients by category
    Given the catalog contains ingredients in categories "Dairy" and "Grains"
    When the Owner filters by category "Dairy"
    Then only ingredients in the "Dairy" category are displayed

  Scenario: Sort ingredients by cost_per_base_unit ascending
    Given the catalog contains multiple ingredients with different costs
    When the Owner sorts by "cost_per_base_unit" ascending
    Then the ingredient with the lowest cost_per_base_unit is displayed first

  Scenario: Sort ingredients by last_updated descending
    Given the catalog contains multiple ingredients with different update timestamps
    When the Owner sorts by "last_updated" descending
    Then the most recently updated ingredient is displayed first

  Scenario: Paginate the ingredient list (default 20 per page)
    Given 45 active ingredients exist in the system
    When the Owner opens page 1 of the Ingredient Catalog
    Then exactly 20 ingredients are displayed
    And pagination controls show 3 pages total

  # ── Edge Cases ──────────────────────────────────────────────────────────────

  Scenario: Empty catalog shows appropriate message
    Given no active ingredients exist in the system
    When the Owner opens the Ingredient Catalog page
    Then a message "No ingredients found" is displayed

  Scenario: Search with no matching results
    Given the catalog contains "Wheat Flour" and "Whole Milk"
    When the Owner searches for "vanilla"
    Then the list is empty
    And a message "No ingredients match your search" is displayed

  Scenario: Inactive ingredients do not appear in the main catalog
    Given one soft-deleted ingredient "Old Sugar" exists (is_active = false)
    When the Owner opens the Ingredient Catalog page
    Then "Old Sugar" is not displayed in the active list
```

---

### US-RM-03 — Update an Ingredient's Price

```gherkin
Feature: Update an Ingredient's Price
  As an Owner
  I want to update the purchase price of an existing ingredient
  So that all recipes using it immediately reflect the new cost

  # ── Happy Path ─────────────────────────────────────────────────────────────

  Scenario: Successfully update purchase_price and recalculate cost_per_base_unit
    Given an active ingredient "Wheat Flour" with purchase_price 1.50 and purchase_quantity_in_base_unit 1000
    When the Owner updates purchase_price to 1.80
    Then cost_per_base_unit is recalculated as 0.001800
    And a price_history record is created with:
      | Field        | Value          |
      | old_price    | 1.50           |
      | new_price    | 1.80           |
      | price_source | MANUAL         |
      | changed_at   | (current time) |

  Scenario: Successfully update purchase_quantity_in_base_unit and recalculate cost
    Given an active ingredient "Whole Milk" with purchase_price 0.90 and purchase_quantity_in_base_unit 1000
    When the Owner updates purchase_quantity_in_base_unit to 2000
    Then cost_per_base_unit is recalculated as 0.000450
    And a price_history record is created

  Scenario: Confirmation dialog shows the number of affected recipes
    Given an ingredient "Butter" is used in 3 active recipes
    When the Owner begins editing the purchase_price of "Butter"
    Then a confirmation dialog is shown with the message: "This price change will affect 3 recipes."

  Scenario: Cost breakdown of affected recipes reflects the updated cost immediately
    Given an ingredient "Sugar" is used in recipe "Vanilla Cake"
    And the Owner updates the purchase_price of "Sugar"
    When the Owner views the cost breakdown of "Vanilla Cake"
    Then the raw material cost for "Sugar" reflects the new cost_per_base_unit

  # ── Edge Cases ──────────────────────────────────────────────────────────────

  Scenario: Reject update when new purchase_price is zero
    Given an active ingredient "Salt" exists
    When the Owner submits a purchase_price update of 0
    Then the system returns a validation error: "purchase_price must be greater than zero"
    And no price_history record is created

  Scenario: Reject update when new purchase_price is negative
    Given an active ingredient "Eggs" exists
    When the Owner submits a purchase_price update of -1.00
    Then the system returns a validation error: "purchase_price must be greater than zero"
    And no price_history record is created

  Scenario: Price update on ingredient with no linked recipes shows zero affected
    Given an active ingredient "Saffron" is not used in any recipe
    When the Owner begins editing the purchase_price of "Saffron"
    Then the confirmation dialog shows: "This price change will affect 0 recipes."
```

---

### US-RM-04 — Soft-Delete an Ingredient

```gherkin
Feature: Soft-Delete an Ingredient
  As an Owner
  I want to deactivate an ingredient I no longer use
  So that historical cost data is preserved for past recipe records

  # ── Happy Path ─────────────────────────────────────────────────────────────

  Scenario: Deactivate an ingredient not used in any active recipe
    Given an active ingredient "Old Yeast" is not used in any active recipe
    When the Owner deactivates "Old Yeast"
    Then the ingredient's is_active flag is set to false
    And "Old Yeast" does not appear in ingredient search dropdowns
    And the underlying data record is not deleted from the database

  Scenario: Deactivated ingredient appears in the Archived Ingredients view
    Given "Old Yeast" has been deactivated
    When the Owner opens the "Archived Ingredients" view
    Then "Old Yeast" is listed there

  Scenario: Restore a previously deactivated ingredient
    Given "Old Yeast" is in the Archived Ingredients view
    When the Owner clicks "Restore" on "Old Yeast"
    Then is_active is set to true
    And "Old Yeast" reappears in the active ingredient catalog

  # ── Edge Cases ──────────────────────────────────────────────────────────────

  Scenario: Warning shown when deactivating an ingredient used in active recipes
    Given an active ingredient "Butter" is used in 2 active recipes
    When the Owner attempts to deactivate "Butter"
    Then a warning is shown: "This ingredient is used in 2 recipes. Deactivating it will mark those recipe lines as using an inactive ingredient."
    And the deactivation proceeds only after the Owner confirms

  Scenario: Inactive ingredient is excluded from recipe ingredient search
    Given an ingredient "Old Yeast" is deactivated (is_active = false)
    When the Owner searches for ingredients to add to a recipe
    Then "Old Yeast" does not appear in the search results

  Scenario: Hard delete is rejected by the API
    Given an active ingredient "Vanilla Extract" exists
    When a DELETE request is sent to the API endpoint for that ingredient
    Then the system performs a soft delete (is_active = false)
    And the ingredient record remains in the database
```

---

### US-RM-05 — Categorize Ingredients

```gherkin
Feature: Categorize Ingredients
  As an Owner
  I want to assign and manage ingredient categories
  So that I can filter my catalog and analyze costs by ingredient type

  # ── Happy Path ─────────────────────────────────────────────────────────────

  Scenario: Assign a category when creating a new ingredient
    Given the category "Dairy" exists in the system
    When the Owner creates a new ingredient "Heavy Cream" and selects category "Dairy"
    Then the ingredient is saved with category "Dairy"
    And it appears when filtering the catalog by "Dairy"

  Scenario: Create a new category
    Given no category named "Sweeteners" exists
    When the Owner creates a new category named "Sweeteners"
    Then "Sweeteners" appears in the category dropdown list

  Scenario: Rename an existing category
    Given the category "Grains" exists
    When the Owner renames "Grains" to "Flour & Grains"
    Then all ingredients previously assigned to "Grains" now show "Flour & Grains"

  Scenario: Delete a category that has no active ingredients
    Given the category "Spices" has no active ingredients assigned to it
    When the Owner deletes the category "Spices"
    Then "Spices" is removed from the category list

  # ── Edge Cases ──────────────────────────────────────────────────────────────

  Scenario: Reject deletion of a category that has active ingredients
    Given the category "Dairy" has 3 active ingredients assigned to it
    When the Owner tries to delete the category "Dairy"
    Then the system returns an error: "Category cannot be deleted because it is assigned to active ingredients."
    And the category "Dairy" remains in the system

  Scenario: Filter catalog by category shows only matching ingredients
    Given the catalog has ingredients in "Dairy" and "Grains"
    When the Owner filters by "Dairy"
    Then only "Dairy" ingredients are shown in the list
```

---

## MODULE 2 — Packaging

---

### US-PK-01 — Add a Packaging Item

```gherkin
Feature: Add a Packaging Item
  As an Owner
  I want to register a packaging item with its unit cost
  So that packaging costs are explicitly captured and not estimated

  # ── Happy Path ─────────────────────────────────────────────────────────────

  Scenario: Successfully add a packaging item
    Given the Owner is on the "Add Packaging Item" form
    When the Owner submits the following data:
      | Field            | Value             |
      | name             | Kraft Box 500g    |
      | unit_cost        | 0.35              |
      | unit_description | per box           |
    Then the packaging item is saved as active
    And created_at and updated_at timestamps are recorded

  Scenario: Successfully add a packaging item with optional notes
    Given the Owner is on the "Add Packaging Item" form
    When the Owner submits valid required fields plus notes: "Use for cakes up to 500g"
    Then the packaging item is saved with the provided notes

  # ── Edge Cases ──────────────────────────────────────────────────────────────

  Scenario: Reject submission when name is missing
    Given the Owner is on the "Add Packaging Item" form
    When the Owner submits the form without a name
    Then the system returns a validation error: "name is required"
    And no packaging item is created

  Scenario: Reject submission when unit_cost is zero or negative
    Given the Owner is on the "Add Packaging Item" form
    When the Owner submits a unit_cost of 0
    Then the system returns a validation error: "unit_cost must be greater than zero"
    And no packaging item is created

  Scenario: Reject submission when unit_description is missing
    Given the Owner is on the "Add Packaging Item" form
    When the Owner submits the form without unit_description
    Then the system returns a validation error: "unit_description is required"
    And no packaging item is created
```

---

### US-PK-02 — View the Packaging Catalog

```gherkin
Feature: View the Packaging Catalog
  As an Owner
  I want to see a list of all my packaging items with their unit costs
  So that I can manage and audit packaging expenses separately

  # ── Happy Path ─────────────────────────────────────────────────────────────

  Scenario: Display all active packaging items with correct columns
    Given 3 active packaging items exist
    When the Owner opens the Packaging Catalog page
    Then the list displays: name, unit_cost, unit_description, last_updated

  Scenario: Search packaging items by name
    Given the catalog contains "Kraft Box 500g" and "Plastic Bag"
    When the Owner searches for "kraft"
    Then only "Kraft Box 500g" is displayed

  Scenario: Sort packaging items by unit_cost ascending
    Given packaging items with costs 0.35, 0.10, and 0.80 exist
    When the Owner sorts by unit_cost ascending
    Then the item with cost 0.10 is displayed first

  # ── Edge Cases ──────────────────────────────────────────────────────────────

  Scenario: Empty catalog shows appropriate message
    Given no active packaging items exist
    When the Owner opens the Packaging Catalog page
    Then a message "No packaging items found" is displayed
```

---

### US-PK-03 — Update a Packaging Item's Cost

```gherkin
Feature: Update a Packaging Item's Cost
  As an Owner
  I want to update the unit cost of a packaging item
  So that the final product cost recalculates automatically

  # ── Happy Path ─────────────────────────────────────────────────────────────

  Scenario: Successfully update unit_cost and propagate to recipes
    Given a packaging item "Kraft Box 500g" with unit_cost 0.35 is used in 2 recipes
    When the Owner updates unit_cost to 0.40
    Then a packaging_price_history record is created with old_price 0.35 and new_price 0.40
    And the cost breakdown of those 2 recipes reflects the new unit_cost

  Scenario: Confirmation dialog shows the number of affected recipes
    Given "Kraft Box 500g" is used in 2 recipes
    When the Owner begins editing the unit_cost of "Kraft Box 500g"
    Then a confirmation dialog shows: "This price change will affect 2 recipes."

  # ── Edge Cases ──────────────────────────────────────────────────────────────

  Scenario: Reject update when new unit_cost is zero
    Given an active packaging item "Plastic Bag" exists
    When the Owner submits a unit_cost update of 0
    Then the system returns a validation error: "unit_cost must be greater than zero"
    And no packaging_price_history record is created
```

---

### US-PK-04 — Deactivate a Packaging Item

```gherkin
Feature: Deactivate a Packaging Item
  As an Owner
  I want to deactivate a packaging item I no longer use
  So that it is removed from future recipe creation without losing historical data

  # ── Happy Path ─────────────────────────────────────────────────────────────

  Scenario: Deactivate a packaging item not used in any recipe
    Given an active packaging item "Old Label" is not used in any recipe
    When the Owner deactivates "Old Label"
    Then is_active is set to false
    And "Old Label" does not appear in recipe packaging selection dropdowns
    And the record is not deleted from the database

  # ── Edge Cases ──────────────────────────────────────────────────────────────

  Scenario: Warning shown when deactivating a packaging item used in active recipes
    Given a packaging item "Kraft Box 500g" is actively used in 3 recipes
    When the Owner attempts to deactivate "Kraft Box 500g"
    Then a warning is displayed: "This packaging item is used in 3 recipes. Deactivating it may affect those recipes."
    And the deactivation proceeds only after the Owner confirms
```

---

### US-PK-05 — Create a Packaging Kit

```gherkin
Feature: Create a Packaging Kit
  As an Owner
  I want to group individual packaging items into a named kit
  So that I can assign a complete packaging cost to a recipe in one step

  # ── Happy Path ─────────────────────────────────────────────────────────────

  Scenario: Successfully create a packaging kit with multiple items
    Given the following active packaging items exist:
      | name    | unit_cost |
      | Box     | 0.35      |
      | Label   | 0.05      |
      | Ribbon  | 0.10      |
    When the Owner creates a kit named "Celebration Cake Kit" with:
      | packaging_item | quantity |
      | Box            | 1        |
      | Label          | 1        |
      | Ribbon         | 1        |
    Then the kit is saved with total_cost 0.50
    And the total_cost is auto-calculated as sum(item.unit_cost * quantity)

  Scenario: Assign a kit to a recipe as a single packaging line
    Given a kit "Celebration Cake Kit" with total_cost 0.50 exists
    When the Owner adds "Celebration Cake Kit" to recipe "Birthday Cake" with quantity 1
    Then a recipe packaging line is created with line_total = 0.50

  Scenario: Editing a kit item cost recalculates kit total and propagates to recipes
    Given kit "Celebration Cake Kit" has total_cost 0.50
    And it is used in 1 recipe
    When the Owner updates the "Box" unit_cost to 0.45
    Then the kit's total_cost updates to 0.60
    And the affected recipe's packaging cost reflects the new total

  # ── Edge Cases ──────────────────────────────────────────────────────────────

  Scenario: Reject kit creation when name is missing
    Given the Owner is on the "Create Packaging Kit" form
    When the Owner submits the form without a kit name
    Then the system returns a validation error: "Kit name is required"
    And no kit is created

  Scenario: Reject kit creation with no packaging items
    Given the Owner is on the "Create Packaging Kit" form
    When the Owner submits the form with zero packaging items
    Then the system returns a validation error: "A kit must include at least one packaging item"
    And no kit is created

  Scenario: Reject kit item with quantity of zero
    Given the Owner is creating a kit
    When the Owner sets quantity to 0 for a packaging item
    Then the system returns a validation error: "Quantity must be greater than zero"
```

---

## MODULE 3 — Utilities & Overhead

---

### US-UT-01 — Configure Hourly Energy Rates

```gherkin
Feature: Configure Hourly Energy Rates
  As an Owner
  I want to enter my electricity and gas cost per hour
  So that the system can calculate the energy cost of any recipe

  # ── Happy Path ─────────────────────────────────────────────────────────────

  Scenario: Successfully save electricity and gas hourly rates
    Given the Owner is on the "Utility Rates" configuration screen
    When the Owner submits:
      | Field                       | Value |
      | electricity_cost_per_hour   | 0.15  |
      | gas_cost_per_hour           | 0.10  |
    Then the rates are saved in the energy_rates table with a recorded_at timestamp
    And these rates are used for all new recipe cost calculations

  Scenario: Saving new rates preserves the previous rate entry in history
    Given energy rates electricity=0.15, gas=0.10 were saved previously
    When the Owner saves new rates electricity=0.18, gas=0.12
    Then the energy_rates table contains both the old and new rows
    And the most recent row (latest recorded_at) is used for new calculations

  # ── Edge Cases ──────────────────────────────────────────────────────────────

  Scenario: Reject submission when electricity_cost_per_hour is missing
    Given the Owner is on the "Utility Rates" screen
    When the Owner submits the form without electricity_cost_per_hour
    Then the system returns a validation error: "electricity_cost_per_hour is required"
    And no energy_rates record is created

  Scenario: Reject submission when any rate is negative
    Given the Owner is on the "Utility Rates" screen
    When the Owner submits gas_cost_per_hour of -0.05
    Then the system returns a validation error: "gas_cost_per_hour must be zero or greater"
    And no energy_rates record is created

  Scenario: Energy rate of zero is accepted (no energy cost)
    Given the Owner is on the "Utility Rates" screen
    When the Owner submits electricity_cost_per_hour = 0 and gas_cost_per_hour = 0
    Then the rates are saved successfully
    And recipes will incur zero energy cost
```

---

### US-UT-02 — Configure Labor Rates

```gherkin
Feature: Configure Labor Rates
  As an Owner
  I want to define one or more labor rates with a cost per hour
  So that the human time invested in a recipe is accurately costed

  # ── Happy Path ─────────────────────────────────────────────────────────────

  Scenario: Successfully create a labor rate
    Given the Owner is on the "Labor Rates" configuration screen
    When the Owner submits:
      | Field         | Value       |
      | rate_name     | Owner Rate  |
      | cost_per_hour | 12.00       |
    Then the labor rate is saved in the labor_rates table

  Scenario: Multiple labor rates coexist
    Given labor rates "Owner Rate" ($12.00/hr) and "Employee Rate" ($8.00/hr) exist
    When the Owner opens the Labor Rates list
    Then both rates are visible and selectable

  Scenario: Labor rate history is preserved when rate is updated
    Given "Owner Rate" has cost_per_hour 12.00
    When the Owner updates cost_per_hour to 14.00
    Then the labor_rate_history table records old and new values
    And the new cost is used for future recipe calculations

  # ── Edge Cases ──────────────────────────────────────────────────────────────

  Scenario: Reject labor rate creation when rate_name is missing
    Given the Owner is on the "Labor Rates" screen
    When the Owner submits the form without rate_name
    Then the system returns a validation error: "rate_name is required"
    And no labor rate is created

  Scenario: Reject labor rate creation when cost_per_hour is zero or negative
    Given the Owner is on the "Labor Rates" screen
    When the Owner submits cost_per_hour of 0
    Then the system returns a validation error: "cost_per_hour must be greater than zero"
    And no labor rate is created
```

---

### US-UT-03 — Configure an Overhead Rate

```gherkin
Feature: Configure an Overhead Rate
  As an Owner
  I want to define an overhead rate (flat or percentage)
  So that indirect costs like rent and water are distributed across all products

  # ── Happy Path ─────────────────────────────────────────────────────────────

  Scenario: Configure a flat-per-batch overhead
    Given the Owner is on the "Overhead" configuration screen
    When the Owner submits:
      | overhead_type  | FLAT_PER_BATCH |
      | overhead_value | 2.50           |
    Then the overhead config is saved
    And any recipe's total batch cost includes an additional 2.50

  Scenario: Configure a percentage-of-direct-cost overhead
    Given the Owner is on the "Overhead" configuration screen
    When the Owner submits:
      | overhead_type  | PERCENTAGE_OF_DIRECT_COST |
      | overhead_value | 10                        |
    Then the overhead config is saved
    And a recipe with direct costs of 20.00 shows an overhead contribution of 2.00

  Scenario: Overhead defaults to zero when not configured
    Given no overhead config has been saved
    When the system calculates a recipe's total batch cost
    Then overhead contribution is 0.00

  Scenario: Overhead history is preserved when configuration is updated
    Given overhead is set to FLAT_PER_BATCH 2.50
    When the Owner updates overhead to PERCENTAGE_OF_DIRECT_COST 10
    Then the previous config is retained in history
    And only the latest config is used for new calculations

  # ── Edge Cases ──────────────────────────────────────────────────────────────

  Scenario: Reject overhead configuration when overhead_value is negative
    Given the Owner is on the "Overhead" configuration screen
    When the Owner submits overhead_value of -5
    Then the system returns a validation error: "overhead_value must be zero or greater"
    And no overhead config is saved

  Scenario: Reject overhead configuration when overhead_type is invalid
    Given the Owner is on the "Overhead" configuration screen
    When the Owner submits overhead_type of "HOURLY"
    Then the system returns a validation error: "overhead_type must be FLAT_PER_BATCH or PERCENTAGE_OF_DIRECT_COST"
```

---

## MODULE 4 — Recipe Costing Engine

---

### US-RE-01 — Create a New Recipe

```gherkin
Feature: Create a New Recipe
  As an Owner
  I want to create a new recipe with its basic production parameters
  So that I have a defined formula to attach costs to

  # ── Happy Path ─────────────────────────────────────────────────────────────

  Scenario: Successfully create a recipe with all required fields
    Given the Owner is on the "Create Recipe" form
    And at least one labor rate "Owner Rate" exists
    When the Owner submits the following data:
      | Field                    | Value      |
      | recipe_name              | Vanilla Cake |
      | batch_size               | 12         |
      | yield_unit               | slices     |
      | production_time_minutes  | 90         |
      | energy_type              | ELECTRIC   |
      | labor_rate_id            | <id of "Owner Rate"> |
      | labor_hours              | 1.5        |
    Then the recipe is saved with status DRAFT
    And source is automatically set to MANUAL
    And created_at and updated_at timestamps are recorded

  Scenario: Recipe starts in DRAFT status and can be published to ACTIVE
    Given a recipe "Vanilla Cake" exists in DRAFT status
    And it has at least one ingredient or sub-recipe line
    When the Owner publishes the recipe
    Then the recipe status changes to ACTIVE

  Scenario: Recipe can be soft-deleted (ARCHIVED)
    Given an ACTIVE recipe "Vanilla Cake" exists
    When the Owner archives the recipe
    Then the recipe status changes to ARCHIVED
    And the underlying record is not deleted from the database

  # ── Edge Cases ──────────────────────────────────────────────────────────────

  Scenario: Reject recipe creation when recipe_name is missing
    Given the Owner is on the "Create Recipe" form
    When the Owner submits the form without recipe_name
    Then the system returns a validation error: "recipe_name is required"
    And no recipe is created

  Scenario: Reject recipe creation when batch_size is zero or negative
    Given the Owner is on the "Create Recipe" form
    When the Owner submits batch_size of 0
    Then the system returns a validation error: "batch_size must be a positive integer"
    And no recipe is created

  Scenario: Reject recipe creation when energy_type is invalid
    Given the Owner is on the "Create Recipe" form
    When the Owner submits energy_type of "SOLAR"
    Then the system returns a validation error: "energy_type must be one of: ELECTRIC, GAS, BOTH, NONE"

  Scenario: source field is not editable by the Owner
    Given the Owner is on the "Create Recipe" form
    When the Owner inspects the available form fields
    Then the "source" field is not visible or editable in the UI

  Scenario: Cannot activate a recipe with no ingredient or sub-recipe lines
    Given a DRAFT recipe "Empty Cake" exists with no ingredient or sub-recipe lines
    When the Owner attempts to publish the recipe to ACTIVE
    Then the system returns a validation error: "A recipe must have at least one ingredient line or sub-recipe line to be activated"
    And the recipe remains in DRAFT status
```

---

### US-RE-02 — Add Ingredients to a Recipe

```gherkin
Feature: Add Ingredients to a Recipe
  As an Owner
  I want to add individual ingredients to a recipe with quantities
  So that the system can calculate the total raw material cost

  # ── Happy Path ─────────────────────────────────────────────────────────────

  Scenario: Successfully add an ingredient line to a recipe
    Given a DRAFT recipe "Vanilla Cake" exists
    And an active ingredient "Wheat Flour" with cost_per_base_unit 0.001500 (GRAM) exists
    When the Owner adds 500 grams of "Wheat Flour" to the recipe
    Then a recipe ingredient line is created with:
      | quantity          | 500    |
      | base_unit         | GRAM   |
      | cost_per_base_unit| 0.001500 |
      | line_total_cost   | 0.75   |

  Scenario: Ingredient subtotal updates in real time as lines are added
    Given a DRAFT recipe "Vanilla Cake" with one ingredient line totaling 0.75
    When the Owner adds a second ingredient line totaling 0.30
    Then the ingredient subtotal is displayed as 1.05

  Scenario: Remove an ingredient line and subtotal updates
    Given a DRAFT recipe has two ingredient lines with line totals 0.75 and 0.30
    When the Owner removes the second ingredient line
    Then the ingredient subtotal is displayed as 0.75

  # ── Edge Cases ──────────────────────────────────────────────────────────────

  Scenario: Inactive ingredients do not appear in the ingredient search
    Given an inactive ingredient "Old Yeast" (is_active = false) exists
    When the Owner searches for ingredients in the recipe form
    Then "Old Yeast" is not shown in the search results

  Scenario: Reject adding an ingredient line with zero quantity
    Given a DRAFT recipe and an active ingredient exist
    When the Owner submits a quantity of 0 for the ingredient
    Then the system returns a validation error: "quantity must be greater than zero"
    And no ingredient line is created

  Scenario: line_total_cost = quantity × cost_per_base_unit (calculation accuracy)
    Given an active ingredient "Sugar" with cost_per_base_unit 0.001200
    When the Owner adds 250 grams of "Sugar" to a recipe
    Then the line_total_cost is 0.30
```

---

### US-RE-02b — Add Sub-Recipes to a Recipe

```gherkin
Feature: Add Sub-Recipes to a Recipe
  As an Owner
  I want to add other pre-built recipes as components of a new recipe
  So that I can build composite products without re-entering shared preparation costs

  # ── Happy Path ─────────────────────────────────────────────────────────────

  Scenario: Successfully add an ACTIVE sub-recipe line
    Given an ACTIVE recipe "Sponge Cake" with cost_per_unit of 3.50 exists
    And a DRAFT recipe "Birthday Cake" exists
    When the Owner adds 2 units of "Sponge Cake" to "Birthday Cake"
    Then a sub-recipe line is created with:
      | sub_recipe_name | Sponge Cake |
      | quantity        | 2           |
      | cost_per_unit   | 3.50        |
      | line_total_cost | 7.00        |

  Scenario: Sub-recipe subtotal updates in real time
    Given "Birthday Cake" already has a sub-recipe line totaling 7.00
    When the Owner adds a second sub-recipe line totaling 2.50
    Then the sub-recipe subtotal is displayed as 9.50

  # ── Edge Cases ──────────────────────────────────────────────────────────────

  Scenario: Reject self-referencing sub-recipe
    Given an ACTIVE recipe "Sponge Cake" with id "abc-123"
    When a request is made to add "Sponge Cake" as a sub-recipe of itself
    Then the system returns a validation error: "A recipe cannot reference itself as a sub-recipe"

  Scenario: Reject adding a DRAFT recipe as a sub-recipe
    Given a DRAFT recipe "Unfinished Filling" exists
    When the Owner tries to add "Unfinished Filling" as a sub-recipe
    Then "Unfinished Filling" is not available in the sub-recipe search results

  Scenario: Reject adding an ARCHIVED recipe as a sub-recipe
    Given an ARCHIVED recipe "Old Base" exists
    When the Owner tries to add "Old Base" as a sub-recipe
    Then "Old Base" is not available in the sub-recipe search results

  Scenario: Reject sub-recipe line with quantity of zero
    Given an ACTIVE sub-recipe "Sponge Cake" exists
    When the Owner submits a quantity of 0 for "Sponge Cake"
    Then the system returns a validation error: "quantity must be greater than zero"
    And no sub-recipe line is created

  Scenario: Parent recipe reflects updated sub-recipe cost on next view
    Given "Birthday Cake" references "Sponge Cake" as a sub-recipe
    And the cost_per_unit of "Sponge Cake" increases from 3.50 to 4.00 due to ingredient price changes
    When the Owner opens the cost breakdown of the DRAFT "Birthday Cake"
    Then the sub-recipe line for "Sponge Cake" shows cost_per_unit of 4.00
```

---

### US-RE-03 — Add Packaging to a Recipe

```gherkin
Feature: Add Packaging to a Recipe
  As an Owner
  I want to assign packaging items or kits to a recipe with a quantity
  So that packaging costs are included in the final product cost

  # ── Happy Path ─────────────────────────────────────────────────────────────

  Scenario: Successfully add a single packaging item to a recipe
    Given an active packaging item "Kraft Box 500g" with unit_cost 0.35 exists
    And a DRAFT recipe "Birthday Cake" exists
    When the Owner adds 1 unit of "Kraft Box 500g" to the recipe packaging
    Then a packaging line is created with line_total = 0.35
    And the packaging subtotal is displayed as 0.35

  Scenario: Successfully add a packaging kit to a recipe
    Given a packaging kit "Celebration Cake Kit" with total_cost 0.50 exists
    And a DRAFT recipe "Birthday Cake" exists
    When the Owner adds 1 unit of "Celebration Cake Kit" to the recipe
    Then a packaging line is created with line_total = 0.50

  Scenario: Recipe with no packaging has zero packaging cost
    Given a DRAFT recipe "Plain Croissant" is created with no packaging
    When the Owner views the recipe cost breakdown
    Then the Packaging cost line shows 0.00

  # ── Edge Cases ──────────────────────────────────────────────────────────────

  Scenario: Reject packaging line with quantity of zero
    Given an active packaging item "Kraft Box 500g" exists
    When the Owner submits quantity of 0 for the packaging line
    Then the system returns a validation error: "quantity must be greater than zero"
    And no packaging line is created

  Scenario: Inactive packaging item does not appear in recipe selection
    Given a deactivated packaging item "Old Tin" (is_active = false) exists
    When the Owner searches for packaging items to add to a recipe
    Then "Old Tin" is not shown in the search results
```

---

### US-RE-04 — View the Recipe Cost Breakdown

```gherkin
Feature: View the Recipe Cost Breakdown
  As an Owner
  I want to see a full, itemized cost breakdown for any recipe
  So that I know the exact cost per batch and per unit for confident pricing decisions

  Background:
    Given the following configuration exists:
      | electricity_cost_per_hour | 0.15  |
      | gas_cost_per_hour         | 0.10  |
      | default_margin_percent    | 200   |
    And a recipe "Vanilla Cake" exists with:
      | batch_size               | 12       |
      | yield_unit               | slices   |
      | production_time_minutes  | 60       |
      | energy_type              | ELECTRIC |
      | labor_rate               | 12.00/hr |
      | labor_hours              | 1.5      |
    And ingredient lines summing to 5.00
    And packaging lines summing to 1.00

  # ── Happy Path ─────────────────────────────────────────────────────────────

  Scenario: Full itemized cost breakdown is displayed correctly
    When the Owner views the cost breakdown for "Vanilla Cake"
    Then the breakdown shows:
      | Category            | Amount |
      | Raw Materials       | 5.00   |
      | Sub-Recipes         | 0.00   |
      | Packaging           | 1.00   |
      | Energy (Electricity)| 0.15   |
      | Labor               | 18.00  |
      | Total Batch Cost    | 24.15  |
      | Cost per Unit       | 2.01   |
    # Energy = (60/60) × 0.15 = 0.15
    # Labor = 1.5 × 12.00 = 18.00
    # Cost per Unit = 24.15 / 12 = 2.0125

  Scenario: Suggested Retail Price is calculated using default margin
    Given the cost_per_unit is 2.01 and default_margin_percent is 200
    When the Owner views the cost breakdown
    Then the Suggested Retail Price is displayed as 6.03
    # SRP = 2.01 × (1 + 200/100) = 2.01 × 3 = 6.03

  Scenario: Individual recipe overrides the global margin
    Given "Vanilla Cake" has a margin_override_percent of 150
    And cost_per_unit is 2.01
    When the Owner views the cost breakdown
    Then the Suggested Retail Price is displayed as 5.03
    # SRP = 2.01 × (1 + 150/100) = 2.01 × 2.5 = 5.025

  Scenario: Energy cost for GAS energy type uses gas rate
    Given a recipe with energy_type GAS, production_time_minutes 120, and gas_cost_per_hour 0.10
    When the Owner views the cost breakdown
    Then the Energy (Gas) line shows 0.20
    # = (120/60) × 0.10 = 0.20

  Scenario: Energy cost for BOTH energy type includes electricity and gas
    Given a recipe with energy_type BOTH, production_time_minutes 60
    When the Owner views the cost breakdown
    Then Energy (Electricity) is 0.15 and Energy (Gas) is 0.10

  Scenario: Energy cost for NONE energy type is zero
    Given a recipe with energy_type NONE
    When the Owner views the cost breakdown
    Then all energy lines show 0.00

  Scenario: Overhead FLAT_PER_BATCH is added to total batch cost
    Given overhead is configured as FLAT_PER_BATCH with value 2.50
    And the recipe's direct costs (excluding overhead) total 24.15
    When the Owner views the cost breakdown
    Then Overhead shows 2.50
    And Total Batch Cost is 26.65

  Scenario: Overhead PERCENTAGE_OF_DIRECT_COST is applied correctly
    Given overhead is configured as PERCENTAGE_OF_DIRECT_COST with value 10
    And the recipe's direct costs total 24.15
    When the Owner views the cost breakdown
    Then Overhead shows 2.42 (rounded to 2 decimal places)
    And Total Batch Cost is 26.57

  # ── Edge Cases ──────────────────────────────────────────────────────────────

  Scenario: Recipe with no overhead configuration shows zero overhead
    Given no overhead config is saved for the system
    When the Owner views the cost breakdown
    Then the Overhead line shows 0.00

  Scenario: All monetary values use the configured currency symbol
    Given the currency symbol is set to "ARS $"
    When the Owner views the cost breakdown
    Then all monetary values are prefixed with "ARS $"
```

---

### US-RE-05 — Duplicate a Recipe

```gherkin
Feature: Duplicate a Recipe
  As an Owner
  I want to duplicate an existing recipe as a starting point for a variation
  So that I don't have to rebuild similar recipes from scratch

  # ── Happy Path ─────────────────────────────────────────────────────────────

  Scenario: Successfully duplicate an ACTIVE recipe
    Given an ACTIVE recipe "Vanilla Cake" exists with 3 ingredient lines, 1 sub-recipe line, and 1 packaging line
    When the Owner clicks "Duplicate" on "Vanilla Cake"
    Then a new recipe is created with:
      | recipe_name | Vanilla Cake — Copy |
      | status      | DRAFT               |
    And the new recipe has the same 3 ingredient lines, 1 sub-recipe line, and 1 packaging line
    And the new recipe has the same production_time_minutes, energy_type, labor_hours, and labor_rate_id
    And the new recipe has a new unique recipe_id
    And the new recipe has a new created_at timestamp

  Scenario: Original recipe is unaffected by duplication
    Given an ACTIVE recipe "Vanilla Cake" exists
    When the Owner duplicates "Vanilla Cake"
    Then the original "Vanilla Cake" recipe remains ACTIVE and unchanged

  # ── Edge Cases ──────────────────────────────────────────────────────────────

  Scenario: Duplicating a recipe that was already a copy appends "— Copy" again
    Given a DRAFT recipe "Vanilla Cake — Copy" exists
    When the Owner duplicates "Vanilla Cake — Copy"
    Then a new recipe named "Vanilla Cake — Copy — Copy" is created in DRAFT status
```

---

### US-RE-06 — Version a Recipe

```gherkin
Feature: Version a Recipe
  As an Owner
  I want to save a new version of a recipe when I make significant changes
  So that I can track how a recipe's cost has evolved over time

  # ── Happy Path ─────────────────────────────────────────────────────────────

  Scenario: Save a new version of an ACTIVE recipe
    Given an ACTIVE recipe "Vanilla Cake" at version 1 exists
    When the Owner selects "Save as New Version" after making changes
    Then a new recipe record is created at version 2 with status ACTIVE
    And the previous version 1 is set to ARCHIVED status
    And cost_snapshot values are locked on all lines of the new version

  Scenario: View cost breakdown of a prior version (read-only)
    Given "Vanilla Cake" has versions 1 (ARCHIVED) and 2 (ACTIVE)
    When the Owner opens the cost breakdown for version 1
    Then the cost breakdown is displayed in read-only mode
    And the locked cost_snapshot values for that version are used

  Scenario: Only the latest ACTIVE version is used in cost calculations
    Given "Vanilla Cake" has versions 1 (ARCHIVED) and 2 (ACTIVE)
    When another recipe references "Vanilla Cake" as a sub-recipe
    Then the cost_per_unit of version 2 is used for the sub-recipe line

  # ── Edge Cases ──────────────────────────────────────────────────────────────

  Scenario: Cannot save a new version of a DRAFT recipe
    Given a DRAFT recipe "New Cake" exists
    When the Owner attempts to select "Save as New Version"
    Then the option is not available (disabled or hidden) for DRAFT recipes

  Scenario: Cost snapshots on a new version are immutable
    Given "Vanilla Cake" version 2 was saved and cost snapshots were locked
    When the ingredient price for a component is updated
    Then the cost_snapshot values on version 2's lines remain unchanged
    And only DRAFT recipes using that ingredient reflect the new cost
```

---

### US-RE-07 — Configure the Global Margin Target

```gherkin
Feature: Configure the Global Margin Target
  As an Owner
  I want to set a global target margin percentage applied to all recipes by default
  So that the system automatically suggests a retail price for every product

  # ── Happy Path ─────────────────────────────────────────────────────────────

  Scenario: Successfully save a global margin percentage
    Given the Owner is on the "Pricing Settings" screen
    When the Owner submits default_margin_percent = 200
    Then the setting is saved
    And any recipe cost breakdown uses SRP = cost_per_unit × (1 + 200/100) = cost_per_unit × 3

  Scenario: Individual recipe margin override takes precedence over global margin
    Given the global default_margin_percent is 200
    And recipe "Luxury Cake" has margin_override_percent = 300
    And its cost_per_unit is 5.00
    When the Owner views the cost breakdown for "Luxury Cake"
    Then SRP is displayed as 20.00
    # SRP = 5.00 × (1 + 300/100) = 5.00 × 4 = 20.00

  Scenario: Configure the currency symbol
    Given the Owner is on the "Pricing Settings" screen
    When the Owner sets currency_symbol to "€"
    Then all cost breakdowns display values prefixed with "€"

  # ── Edge Cases ──────────────────────────────────────────────────────────────

  Scenario: Reject margin configuration when default_margin_percent is negative
    Given the Owner is on the "Pricing Settings" screen
    When the Owner submits default_margin_percent = -10
    Then the system returns a validation error: "default_margin_percent must be zero or greater"
    And the setting is not saved

  Scenario: Margin of zero results in SRP equal to cost_per_unit
    Given default_margin_percent is set to 0
    And a recipe has cost_per_unit of 5.00
    When the Owner views the cost breakdown
    Then the SRP is displayed as 5.00
    # SRP = 5.00 × (1 + 0/100) = 5.00 × 1 = 5.00
```

---

### US-RE-08 — Search and Filter the Recipe Catalog

```gherkin
Feature: Search and Filter the Recipe Catalog
  As an Owner
  I want to search and filter my list of recipes by name, category, and status
  So that I can quickly find the recipe I need in a growing catalog

  # ── Happy Path ─────────────────────────────────────────────────────────────

  Scenario: Display the recipe list with all required columns
    Given 3 active recipes exist
    When the Owner opens the Recipe Catalog
    Then the list displays: name, category, batch_size, yield_unit, cost_per_unit, SRP, status, last_updated

  Scenario: Search recipes by name
    Given the catalog contains "Vanilla Cake", "Chocolate Cake", and "Croissant"
    When the Owner searches for "cake"
    Then "Vanilla Cake" and "Chocolate Cake" are shown
    And "Croissant" is not shown

  Scenario: Filter recipes by category
    Given the catalog contains recipes in categories "Cakes" and "Breads"
    When the Owner filters by category "Cakes"
    Then only recipes in the "Cakes" category are displayed

  Scenario: Filter recipes by status DRAFT
    Given the catalog has DRAFT, ACTIVE, and ARCHIVED recipes
    When the Owner filters by status "DRAFT"
    Then only DRAFT recipes are displayed

  Scenario: Filter recipes by status ARCHIVED
    Given the catalog has DRAFT, ACTIVE, and ARCHIVED recipes
    When the Owner filters by status "ARCHIVED"
    Then only ARCHIVED recipes are displayed

  Scenario: Sort recipes by cost_per_unit ascending
    Given the catalog has recipes with cost_per_unit values 5.00, 2.50, and 8.00
    When the Owner sorts by cost_per_unit ascending
    Then the recipe with cost_per_unit 2.50 is displayed first

  Scenario: Sort recipes by last_updated descending
    Given multiple recipes with different update timestamps exist
    When the Owner sorts by last_updated descending
    Then the most recently updated recipe is displayed first

  # ── Edge Cases ──────────────────────────────────────────────────────────────

  Scenario: Empty catalog displays appropriate message
    Given no recipes exist in the system
    When the Owner opens the Recipe Catalog
    Then a message "No recipes found" is displayed

  Scenario: Search with no matching results
    Given the catalog contains "Vanilla Cake" and "Croissant"
    When the Owner searches for "muffin"
    Then the list is empty
    And a message "No recipes match your search" is displayed

  Scenario: Combining search and status filter
    Given the catalog has an ACTIVE "Vanilla Cake" and a DRAFT "Vanilla Muffin"
    When the Owner searches for "vanilla" and filters by status "ACTIVE"
    Then only "Vanilla Cake" is displayed
```

---

*Document generated by: QA Automation (AI-assisted) | Sprint: 1 | Date: 2026-05-28*
*Source PRD: PRD_Sprint1.md Rev. 3*
