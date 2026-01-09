# OData v4 Service with SQLAlchemy Integration

A Python implementation of an OData v4 compliant API service that exposes SQLAlchemy models (including Databricks Unity Catalog tables) as OData entities.

## Features

- ✅ OData v4.01 compliant API
- ✅ CSDL XML metadata generation (`$metadata` endpoint)
- ✅ Entity set querying with OData query options:
  - `$filter` - Filter entities
  - `$select` - Select specific properties
  - `$expand` - Expand navigation properties (relationships)
  - `$orderby` - Order results
  - `$top` - Limit number of results
  - `$skip` - Skip number of results
  - `$count` - Get total count
- ✅ SQLAlchemy model to OData entity mapping
- ✅ Databricks SQL warehouse integration
- ✅ Unity Catalog table reflection
- ✅ FastAPI-based REST API

## Installation

```bash
pip install -r requirements.txt
```

## Configuration

Set the following environment variables for Databricks connection:

```bash
export DATABRICKS_SERVER_HOSTNAME="adb-1234567890123456.7.azuredatabricks.net"
export DATABRICKS_HTTP_PATH="/sql/1.0/warehouses/abc123"
export DATABRICKS_TOKEN="your-personal-access-token"  # or DATABRICKS_ACCESS_TOKEN
export DATABRICKS_CATALOG="your_catalog"  # Optional
export DATABRICKS_SCHEMA="your_schema"    # Optional
export DATABRICKS_TABLES="table1,table2"   # Optional, comma-separated list
```

**Note:** The connection string format follows the [Databricks SQLAlchemy documentation](https://docs.databricks.com/aws/en/dev-tools/sqlalchemy).

## Running the Service

```bash
python app.py
```

Or using uvicorn directly:

```bash
uvicorn app:app --host 0.0.0.0 --port 8000
```

The service will be available at `http://localhost:8000`

## API Endpoints

### Service Document
```
GET /odata
```
Returns the OData service document listing all available entity sets.

### Metadata
```
GET /odata/$metadata
```
Returns the OData metadata document (CSDL XML) describing all entity types and entity sets.

### Entity Sets
```
GET /odata/{entity_set}
```
Query an entity set with optional query parameters:
- `$filter` - OData filter expression (e.g., `$filter=name eq 'John'`)
- `$select` - Comma-separated list of properties to select
- `$expand` - Comma-separated list of navigation properties to expand (e.g., `$expand=orders`)
- `$orderby` - Comma-separated list of properties to order by (e.g., `$orderby=name asc`)
- `$top` - Maximum number of results
- `$skip` - Number of results to skip
- `$count` - Include total count in response

Example:
```
GET /odata/customers?$filter=age gt 18&$orderby=name asc&$top=10
```

### Single Entity
```
GET /odata/{entity_set}({key})
```
Get a single entity by its key.

Example:
```
GET /odata/customers(123)
```

## Usage Example

### Using with Custom SQLAlchemy Models

```python
from sqlalchemy import Column, Integer, String
from sqlalchemy.ext.declarative import declarative_base
from odata_lib.service import ODataService
from sqlalchemy.orm import sessionmaker

Base = declarative_base()

class Customer(Base):
    __tablename__ = 'customers'
    
    id = Column(Integer, primary_key=True)
    name = Column(String(100))
    email = Column(String(100))

# Create OData service
odata_service = ODataService(namespace="MyApp")

# Register model
odata_service.register_model(Customer, set_name="Customers")

# Get metadata
metadata_xml = odata_service.get_metadata()
```

### Using with Databricks Unity Catalog

The application automatically reflects tables from Databricks Unity Catalog when configured via environment variables. Tables are automatically registered as OData entity sets.

## OData Query Examples

### Filter
```
GET /odata/customers?$filter=age gt 18
GET /odata/customers?$filter=name eq 'John' and age lt 65
```

### Select
```
GET /odata/customers?$select=name,email
```

### Expand
```
GET /odata/customers?$expand=orders
GET /odata/customers(123)?$expand=orders,address
```

### Order By
```
GET /odata/customers?$orderby=name asc
GET /odata/customers?$orderby=age desc,name asc
```

### Pagination
```
GET /odata/customers?$skip=0&$top=10
GET /odata/customers?$skip=10&$top=10
```

### Count
```
GET /odata/customers?$count=true
```

## Library Structure

- `odata_lib/` - Core OData library
  - `entity_model.py` - OData EDM model classes
  - `sqlalchemy_mapper.py` - SQLAlchemy to OData mapping
  - `metadata.py` - CSDL XML metadata generation
  - `query.py` - OData query option parsing and execution
  - `service.py` - Main OData service class

## Limitations

The current implementation includes:

- Basic `$filter` support (eq, ne, gt, ge, lt, le, contains, startswith, endswith)
- `$select`, `$expand`, `$orderby`, `$top`, `$skip`, `$count`
- Single primary key support for entity retrieval
- `$expand` for navigation properties (relationships)

Not yet implemented (but can be extended):

- Full OData filter expression parser (currently uses regex-based parsing)
- `$search` for full-text search
- Batch requests
- Deep insert/update/delete
- Action and function imports
- Complex types
- Media entities

## References

- [OData v4.01 Protocol Specification](https://docs.oasis-open.org/odata/odata/v4.01/odata-v4.01-part1-protocol.html)
- [OData URL Conventions](https://docs.oasis-open.org/odata/odata/v4.01/os/part2-url-conventions/odata-v4.01-os-part2-url-conventions.html)

## License

MIT

