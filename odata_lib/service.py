"""
OData Service

Main service class that coordinates metadata and query execution.
"""

from typing import Dict, Type, Optional, List, Any
from sqlalchemy.orm import Session, Query
from sqlalchemy import inspect

from .entity_model import EntityType, EntitySet
from .metadata import MetadataBuilder
from .query import QueryOptions, ODataQuery
from .sqlalchemy_mapper import create_entity_set_from_model


class ODataService:
    """OData service that manages entity sets and handles queries"""
    
    def __init__(self, namespace: str = "Default", container_name: str = "Container"):
        self.namespace = namespace
        self.container_name = container_name
        self.metadata_builder = MetadataBuilder(namespace, container_name)
        self.entity_sets: Dict[str, EntitySet] = {}
        self.entity_types: Dict[str, EntityType] = {}
        self.model_classes: Dict[str, Type] = {}
    
    def register_model(
        self,
        model_class: Type,
        set_name: Optional[str] = None,
        namespace: Optional[str] = None,
    ):
        """
        Register a SQLAlchemy model as an OData entity set
        
        Args:
            model_class: SQLAlchemy model class
            set_name: Optional name for the entity set (defaults to table name)
            namespace: Optional namespace override
        """
        ns = namespace or self.namespace
        
        entity_set, entity_type = create_entity_set_from_model(
            model_class,
            namespace=ns,
            set_name=set_name,
        )
        
        self.entity_sets[entity_set.name] = entity_set
        self.entity_types[entity_type.full_name] = entity_type
        self.model_classes[entity_set.name] = model_class
        self.metadata_builder.add_entity_set(entity_set, entity_type)
    
    def get_metadata(self) -> str:
        """Get the OData metadata document (CSDL XML)"""
        return self.metadata_builder.generate_xml()
    
    def get_service_document(self) -> Dict[str, Any]:
        """Get the OData service document"""
        return {
            "@odata.context": "$metadata",
            "value": [
                {
                    "name": name,
                    "kind": "EntitySet",
                    "url": name
                }
                for name, entity_set in self.entity_sets.items()
                if entity_set.include_in_service_document
            ]
        }
    
    def query_entity_set(
        self,
        set_name: str,
        session: Session,
        query_options: QueryOptions,
    ) -> Dict[str, Any]:
        """
        Query an entity set with OData query options
        
        Args:
            set_name: Name of the entity set
            session: SQLAlchemy session
            query_options: Parsed query options
        
        Returns:
            OData response dictionary
        """
        if set_name not in self.model_classes:
            raise ValueError(f"Entity set '{set_name}' not found")
        
        model_class = self.model_classes[set_name]
        base_query = session.query(model_class)
        
        # Apply query options
        odata_query = ODataQuery(base_query, model_class)
        query = odata_query.apply_options(query_options)
        
        # Execute query
        results = query.all()
        
        # Get total count if requested
        count = None
        if query_options.count:
            count = base_query.count()
        
        # Convert results to dictionaries
        items = [self._model_to_dict(result, query_options.expand) for result in results]
        
        response = {
            "@odata.context": f"$metadata#{set_name}",
            "value": items
        }
        
        if count is not None:
            response["@odata.count"] = count
        
        return response
    
    def get_entity(
        self,
        set_name: str,
        entity_key: str,
        session: Session,
        expand_list: Optional[List[str]] = None,
    ) -> Optional[Dict[str, Any]]:
        """
        Get a single entity by key
        
        Args:
            set_name: Name of the entity set
            entity_key: Entity key value
            session: SQLAlchemy session
            expand_list: Optional list of navigation properties to expand
        
        Returns:
            Entity dictionary or None if not found
        """
        if set_name not in self.model_classes:
            raise ValueError(f"Entity set '{set_name}' not found")
        
        model_class = self.model_classes[set_name]
        mapper = inspect(model_class)
        
        # Get primary key column
        pk_columns = [col for col in mapper.columns if col.primary_key]
        if not pk_columns:
            raise ValueError(f"Model {model_class.__name__} has no primary key")
        
        # For simplicity, assume single primary key
        pk_column = pk_columns[0]
        
        # Parse key value (handle different types)
        key_value = self._parse_key_value(entity_key, pk_column.type.python_type)
        
        # Query entity
        query = session.query(model_class).filter(pk_column == key_value)
        
        # Apply $expand if specified
        if expand_list:
            for nav_prop_name in expand_list:
                nav_prop_name = nav_prop_name.strip()
                if hasattr(model_class, nav_prop_name):
                    relationship = getattr(model_class, nav_prop_name)
                    if hasattr(relationship, 'property') and hasattr(relationship.property, 'mapper'):
                        from sqlalchemy.orm import joinedload
                        query = query.options(joinedload(relationship))
        
        entity = query.first()
        
        if entity:
            return self._model_to_dict(entity, expand_list)
        
        return None
    
    def _parse_key_value(self, key_str: str, python_type: Type) -> Any:
        """Parse key string to appropriate Python type"""
        if python_type == int:
            return int(key_str)
        elif python_type == str:
            return key_str
        else:
            return key_str
    
    def _model_to_dict(self, model_instance, expand_list: Optional[List[str]] = None) -> Dict[str, Any]:
        """Convert SQLAlchemy model instance to dictionary"""
        result = {}
        mapper = inspect(model_instance.__class__)
        
        # Add regular properties
        for column in mapper.columns:
            value = getattr(model_instance, column.name)
            # Convert datetime to ISO format string
            if hasattr(value, 'isoformat'):
                value = value.isoformat()
            result[column.name] = value
        
        # Add expanded navigation properties
        if expand_list:
            for nav_prop_name in expand_list:
                nav_prop_name = nav_prop_name.strip()
                if hasattr(model_instance, nav_prop_name):
                    nav_value = getattr(model_instance, nav_prop_name)
                    
                    # Handle relationship (could be single object or collection)
                    if nav_value is None:
                        result[nav_prop_name] = None
                    elif hasattr(nav_value, '__iter__') and not isinstance(nav_value, (str, bytes)):
                        # It's a collection (list)
                        result[nav_prop_name] = [self._model_to_dict(item) for item in nav_value]
                    else:
                        # It's a single related object
                        result[nav_prop_name] = self._model_to_dict(nav_value)
        
        return result

