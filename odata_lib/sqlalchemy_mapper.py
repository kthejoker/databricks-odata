"""
SQLAlchemy to OData Entity Type Mapper

Maps SQLAlchemy models to OData entity types and properties.
"""

from typing import Type, Optional, List
from sqlalchemy import inspect, Column, Integer, String, Boolean, Float, Numeric, DateTime, Date, Time, LargeBinary
from sqlalchemy.orm import DeclarativeBase, RelationshipProperty
from datetime import datetime, date, time

from .entity_model import EntityType, Property, EdmType, NavigationProperty


def sqlalchemy_type_to_edm_type(column: Column) -> EdmType:
    """Map SQLAlchemy column type to OData EDM type"""
    col_type = type(column.type)
    
    if col_type == Integer:
        if hasattr(column.type, 'display_width'):
            # Check if it's a small int
            return EdmType.Int32
        return EdmType.Int64
    elif col_type == String:
        return EdmType.String
    elif col_type == Boolean:
        return EdmType.Boolean
    elif col_type in (Float, Numeric):
        return EdmType.Double
    elif col_type == DateTime:
        return EdmType.DateTimeOffset
    elif col_type == Date:
        return EdmType.Date
    elif col_type == Time:
        return EdmType.TimeOfDay
    elif col_type == LargeBinary:
        return EdmType.Binary
    else:
        # Default to String for unknown types
        return EdmType.String


def map_sqlalchemy_model_to_entity_type(
    model: Type[DeclarativeBase],
    namespace: str = "Default",
    catalog_name: Optional[str] = None,
    schema_name: Optional[str] = None,
) -> EntityType:
    """
    Map a SQLAlchemy model to an OData EntityType
    
    Args:
        model: SQLAlchemy model class
        namespace: OData namespace for the entity type
        catalog_name: Optional catalog name (for Unity Catalog)
        schema_name: Optional schema name (for Unity Catalog)
    
    Returns:
        EntityType instance
    """
    mapper = inspect(model)
    table_name = mapper.mapped_table.name
    
    # Create entity type name from table name
    entity_name = table_name.replace('_', '').title().replace(' ', '')
    
    entity_type = EntityType(
        name=entity_name,
        namespace=namespace,
    )
    
    # Map columns to properties
    for column in mapper.columns:
        edm_type = sqlalchemy_type_to_edm_type(column)
        
        # Check if column is a primary key
        is_key = column.primary_key
        
        # Get nullable status
        nullable = column.nullable if not is_key else False
        
        # Get max length for strings
        max_length = None
        if hasattr(column.type, 'length'):
            max_length = column.type.length
        
        # Get precision and scale for numeric types
        precision = None
        scale = None
        if hasattr(column.type, 'precision'):
            precision = column.type.precision
        if hasattr(column.type, 'scale'):
            scale = column.type.scale
        
        property = Property(
            name=column.name,
            edm_type=edm_type,
            nullable=nullable,
            max_length=max_length,
            precision=precision,
            scale=scale,
            is_key=is_key,
        )
        
        entity_type.add_property(property)
    
    # Map relationships to navigation properties
    for relationship in mapper.relationships:
        # Determine if it's a collection (one-to-many or many-to-many)
        is_collection = relationship.uselist
        
        # Get target entity type name
        target_model = relationship.entity.class_
        target_mapper = inspect(target_model)
        target_table_name = target_mapper.mapped_table.name
        target_entity_name = target_table_name.replace('_', '').title().replace(' ', '')
        
        nav_property = NavigationProperty(
            name=relationship.key,
            relationship=f"{namespace}.{entity_name}_{target_entity_name}",
            from_role=f"{entity_name}_From",
            to_role=f"{target_entity_name}_To",
            target_entity_type=f"{namespace}.{target_entity_name}",
            is_collection=is_collection,
        )
        
        entity_type.add_navigation_property(nav_property)
    
    return entity_type


def create_entity_set_from_model(
    model: Type[DeclarativeBase],
    namespace: str = "Default",
    set_name: Optional[str] = None,
) -> tuple:
    """
    Create an EntitySet and EntityType from a SQLAlchemy model
    
    Returns:
        Tuple of (EntitySet, EntityType)
    """
    from .entity_model import EntitySet
    
    entity_type = map_sqlalchemy_model_to_entity_type(model, namespace)
    
    if set_name is None:
        mapper = inspect(model)
        set_name = mapper.mapped_table.name
    
    entity_set = EntitySet(
        name=set_name,
        entity_type=entity_type.full_name,
    )
    
    return entity_set, entity_type

