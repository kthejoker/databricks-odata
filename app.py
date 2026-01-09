"""
FastAPI OData v4 Service

OData v4 compliant API service with SQLAlchemy integration.
"""

from fastapi import FastAPI, Request, Query, HTTPException, Depends
from fastapi.responses import Response, JSONResponse
from sqlalchemy import create_engine, MetaData, Table, Column, Integer, String, inspect
from sqlalchemy.orm import sessionmaker, Session, declarative_base
from sqlalchemy.pool import QueuePool
from typing import Optional, Dict, Any
import os

from odata_lib.service import ODataService
from odata_lib.query import QueryOptions

app = FastAPI(title="OData v4 Service", version="1.0.0")

# Global OData service instance
odata_service: Optional[ODataService] = None

# SQLAlchemy setup
Base = declarative_base()
engine = None
SessionLocal = None


def get_db() -> Session:
    """Dependency to get database session"""
    if SessionLocal is None:
        raise HTTPException(status_code=500, detail="Database not configured")
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def create_databricks_engine(
    server_hostname: str,
    http_path: str,
    access_token: str,
    catalog: Optional[str] = None,
    schema: Optional[str] = None,
) -> Any:
    """
    Create SQLAlchemy engine for Databricks SQL warehouse
    
    Args:
        server_hostname: Databricks workspace URL (e.g., 'adb-1234567890123456.7.azuredatabricks.net')
        http_path: HTTP path for the SQL warehouse (e.g., '/sql/1.0/warehouses/abc123')
        access_token: Databricks personal access token
        catalog: Optional Unity Catalog name
        schema: Optional schema name
    
    Returns:
        SQLAlchemy engine
    
    Reference: https://docs.databricks.com/aws/en/dev-tools/sqlalchemy
    """
    # Build connection string for databricks-sqlalchemy
    # Format: databricks://token:{token}@{hostname}?http_path={http_path}&catalog={catalog}&schema={schema}
    connection_string = f"databricks://token:{access_token}@{server_hostname}?http_path={http_path}"
    
    # Add catalog and schema as query parameters if provided
    if catalog:
        connection_string += f"&catalog={catalog}"
    if schema:
        connection_string += f"&schema={schema}"
    
    # Create engine with connection pooling
    engine = create_engine(
        connection_string,
        poolclass=QueuePool,
        pool_size=5,
        max_overflow=10,
        pool_pre_ping=True,
    )
    
    return engine


def reflect_tables_from_databricks(
    engine: Any,
    catalog: Optional[str] = None,
    schema: Optional[str] = None,
    table_names: Optional[list] = None,
) -> Dict[str, Any]:
    """
    Reflect tables from Databricks and create SQLAlchemy models dynamically
    
    Args:
        engine: SQLAlchemy engine
        catalog: Unity Catalog name
        schema: Schema name
        table_names: Optional list of table names to reflect (if None, reflects all)
    
    Returns:
        Dictionary mapping table names to model classes
    """
    metadata = MetaData()
    
    # For Unity Catalog, schema format is typically "catalog.schema"
    # Reflect tables - SQLAlchemy will use the current connection's catalog/schema
    try:
        if table_names:
            # Reflect specific tables
            for table_name in table_names:
                # Handle fully qualified names (catalog.schema.table)
                if '.' in table_name:
                    parts = table_name.split('.')
                    if len(parts) == 3:
                        # catalog.schema.table
                        reflect_schema = f"{parts[0]}.{parts[1]}"
                        table_only = parts[2]
                    elif len(parts) == 2:
                        # schema.table or catalog.table
                        reflect_schema = parts[0]
                        table_only = parts[1]
                    else:
                        reflect_schema = None
                        table_only = table_name
                    
                    metadata.reflect(
                        bind=engine,
                        schema=reflect_schema,
                        only=[table_only],
                    )
                else:
                    # Simple table name - use current schema
                    metadata.reflect(
                        bind=engine,
                        only=[table_name],
                    )
        else:
            # Reflect all tables in the current schema
            metadata.reflect(bind=engine)
    except Exception as e:
        # If reflection fails, try without schema specification
        print(f"Warning: Table reflection issue: {e}")
        metadata.reflect(bind=engine, only=table_names)
    
    # Create model classes dynamically
    models = {}
    
    for table_name, table in metadata.tables.items():
        # Check if table has primary keys - skip if it doesn't
        # SQLAlchemy ORM requires primary keys for entity mapping
        if len(table.primary_key.columns) == 0:
            print(f"Warning: Skipping table '{table_name}' - no primary key found")
            continue
        
        # Clean table name for class name
        class_name = table_name.replace('.', '_').replace('-', '_').title().replace(' ', '')
        
        # Create a model class for this table
        model_class = type(
            class_name,
            (Base,),
            {
                '__table__': table,
                '__tablename__': table.name,
            }
        )
        
        # Use simple table name (last part after dots) as the key for entity set
        simple_name = table_name.split('.')[-1] if '.' in table_name else table_name
        models[simple_name] = model_class
    
    return models


@app.on_event("startup")
async def startup_event():
    """Initialize OData service on startup"""
    global odata_service, engine, SessionLocal
    
    # Check if Databricks connection is configured
    # Support both DATABRICKS_TOKEN and DATABRICKS_ACCESS_TOKEN for compatibility
    access_token = os.getenv("DATABRICKS_TOKEN") or os.getenv("DATABRICKS_ACCESS_TOKEN")
    server_hostname = os.getenv("DATABRICKS_SERVER_HOSTNAME")
    http_path = os.getenv("DATABRICKS_HTTP_PATH")
    catalog = os.getenv("DATABRICKS_CATALOG")
    schema = os.getenv("DATABRICKS_SCHEMA")
    
    if server_hostname and http_path and access_token:
        # Create Databricks engine
        engine = create_databricks_engine(
            server_hostname=server_hostname,
            http_path=http_path,
            access_token=access_token,
            catalog=catalog,
            schema=schema,
        )
        
        # Create session factory
        SessionLocal = sessionmaker(bind=engine)
        
        # Reflect tables and create models
        table_names = os.getenv("DATABRICKS_TABLES")
        table_list = table_names.split(",") if table_names else None
        
        models = reflect_tables_from_databricks(
            engine,
            catalog=catalog,
            schema=schema,
            table_names=table_list,
        )
        
        # Initialize OData service
        odata_service = ODataService(
            namespace=catalog or "Default",
            container_name="Container",
        )
        
        # Register all models
        for table_name, model_class in models.items():
            # Use simple table name (without catalog.schema prefix) for entity set name
            simple_name = table_name.split('.')[-1]
            odata_service.register_model(
                model_class,
                set_name=simple_name,
            )
    else:
        # Initialize empty service (for testing without Databricks)
        odata_service = ODataService()


@app.get("/")
async def root():
    """Root endpoint - redirects to service document"""
    if odata_service is None:
        return {
            "message": "OData v4 Service",
            "status": "not_configured",
            "service_document": "/odata",
            "metadata": "/odata/$metadata"
        }
    
    # Get available entity sets
    entity_sets = list(odata_service.entity_sets.keys()) if odata_service else []
    
    return {
        "message": "OData v4 Service",
        "status": "ready",
        "service_document": "/odata",
        "metadata": "/odata/$metadata",
        "available_entity_sets": entity_sets,
        "example_queries": {
            "service_document": "curl http://localhost:8000/odata",
            "metadata": "curl 'http://localhost:8000/odata/$metadata'",
            "entity_set": f"curl http://localhost:8000/odata/{entity_sets[0] if entity_sets else 'entity_set_name'}"
        }
    }


@app.get("/odata")
async def service_document():
    """OData service document"""
    if odata_service is None:
        raise HTTPException(status_code=500, detail="OData service not initialized")
    
    return odata_service.get_service_document()


@app.get("/odata/$metadata")
async def metadata():
    """OData metadata endpoint (CSDL XML)"""
    if odata_service is None:
        raise HTTPException(status_code=500, detail="OData service not initialized")
    
    metadata_xml = odata_service.get_metadata()
    
    return Response(
        content=metadata_xml,
        media_type="application/xml",
        headers={
            "OData-Version": "4.01",
        }
    )


@app.get("/odata/{entity_set}")
async def get_entity_set(
    entity_set: str,
    request: Request,
    db: Session = Depends(get_db),
    filter: Optional[str] = Query(None, alias="$filter"),
    select: Optional[str] = Query(None, alias="$select"),
    expand: Optional[str] = Query(None, alias="$expand"),
    orderby: Optional[str] = Query(None, alias="$orderby"),
    top: Optional[int] = Query(None, alias="$top"),
    skip: Optional[int] = Query(None, alias="$skip"),
    count: Optional[bool] = Query(None, alias="$count"),
    search: Optional[str] = Query(None, alias="$search"),
):
    """Get entities from an entity set with OData query options"""
    if odata_service is None:
        raise HTTPException(status_code=500, detail="OData service not initialized")
    
    # Parse query parameters
    query_params = {
        "$filter": filter,
        "$select": select,
        "$expand": expand,
        "$orderby": orderby,
        "$top": top,
        "$skip": skip,
        "$count": count,
        "$search": search,
    }
    
    # Remove None values
    query_params = {k: v for k, v in query_params.items() if v is not None}
    
    # Create query options
    query_options = QueryOptions.from_query_params(query_params)
    
    try:
        result = odata_service.query_entity_set(
            entity_set,
            db,
            query_options,
        )
        
        return JSONResponse(
            content=result,
            headers={
                "OData-Version": "4.01",
            }
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/odata/{entity_set}({key})")
async def get_entity(
    entity_set: str,
    key: str,
    db: Session = Depends(get_db),
    expand: Optional[str] = Query(None, alias="$expand"),
):
    """Get a single entity by key"""
    if odata_service is None:
        raise HTTPException(status_code=500, detail="OData service not initialized")
    
    try:
        expand_list = [e.strip() for e in expand.split(',')] if expand else None
        entity = odata_service.get_entity(entity_set, key, db, expand_list=expand_list)
        
        if entity is None:
            raise HTTPException(status_code=404, detail="Entity not found")
        
        return JSONResponse(
            content=entity,
            headers={
                "OData-Version": "4.01",
            }
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)

