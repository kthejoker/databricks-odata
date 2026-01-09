# Quick Start Guide

## Setup

1. Install dependencies:
```bash
pip install -r requirements.txt
```

2. Configure Databricks connection (optional - for Unity Catalog):
```bash
export DATABRICKS_SERVER_HOSTNAME="your-workspace.databricks.net"
export DATABRICKS_HTTP_PATH="/sql/1.0/warehouses/your-warehouse-id"
export DATABRICKS_TOKEN="your-token"  # or DATABRICKS_ACCESS_TOKEN
export DATABRICKS_CATALOG="your_catalog"
export DATABRICKS_SCHEMA="your_schema"
```

**Reference:** [Databricks SQLAlchemy Documentation](https://docs.databricks.com/aws/en/dev-tools/sqlalchemy)

3. Run the service:
```bash
python app.py
```

## Testing the API

### 1. Get Service Document
```bash
curl http://localhost:8000/odata
```

### 2. Get Metadata
```bash
curl http://localhost:8000/odata/\$metadata
```

### 3. Query Entity Set
```bash
# Get all entities
curl http://localhost:8000/odata/your_table

# Filter
curl "http://localhost:8000/odata/your_table?\$filter=age gt 18"

# Order by
curl "http://localhost:8000/odata/your_table?\$orderby=name asc"

# Pagination
curl "http://localhost:8000/odata/your_table?\$skip=0&\$top=10"

# Combined
curl "http://localhost:8000/odata/your_table?\$filter=age gt 18&\$orderby=name asc&\$top=10&\$count=true"
```

### 4. Get Single Entity
```bash
curl http://localhost:8000/odata/your_table\(123\)
```

## Using the Library Directly

```python
from sqlalchemy import Column, Integer, String
from sqlalchemy.ext.declarative import declarative_base
from odata_lib.service import ODataService

Base = declarative_base()

class MyModel(Base):
    __tablename__ = 'my_table'
    id = Column(Integer, primary_key=True)
    name = Column(String(100))

# Create service
service = ODataService(namespace="MyApp")

# Register model
service.register_model(MyModel, set_name="MyTable")

# Get metadata
metadata = service.get_metadata()
```

