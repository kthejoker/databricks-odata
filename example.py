"""
Example usage of the OData library with custom SQLAlchemy models
"""

from sqlalchemy import Column, Integer, String, create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
from odata_lib.service import ODataService
from odata_lib.query import QueryOptions

# Create a simple SQLAlchemy model
Base = declarative_base()

class Customer(Base):
    __tablename__ = 'customers'
    
    id = Column(Integer, primary_key=True)
    name = Column(String(100), nullable=False)
    email = Column(String(100))
    age = Column(Integer)

class Order(Base):
    __tablename__ = 'orders'
    
    id = Column(Integer, primary_key=True)
    customer_id = Column(Integer)
    total = Column(Integer)


def example_usage():
    """Example of using the OData service"""
    
    # Create OData service
    odata_service = ODataService(
        namespace="ExampleApp",
        container_name="ExampleContainer",
    )
    
    # Register models
    odata_service.register_model(Customer, set_name="Customers")
    odata_service.register_model(Order, set_name="Orders")
    
    # Get metadata
    metadata_xml = odata_service.get_metadata()
    print("Metadata XML:")
    print(metadata_xml)
    print("\n" + "="*50 + "\n")
    
    # Get service document
    service_doc = odata_service.get_service_document()
    print("Service Document:")
    print(service_doc)
    print("\n" + "="*50 + "\n")
    
    # Example query options
    query_options = QueryOptions.from_query_params({
        "$filter": "age gt 18",
        "$orderby": "name asc",
        "$top": 10,
        "$count": True,
    })
    
    print("Query Options:")
    print(f"Filter: {query_options.filter}")
    print(f"OrderBy: {query_options.orderby}")
    print(f"Top: {query_options.top}")
    print(f"Count: {query_options.count}")


if __name__ == "__main__":
    example_usage()

