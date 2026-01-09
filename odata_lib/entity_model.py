"""
OData Entity Data Model (EDM) components
"""

from typing import Optional, List, Dict, Any
from enum import Enum


class EdmType(str, Enum):
    """OData EDM primitive types"""
    String = "Edm.String"
    Int32 = "Edm.Int32"
    Int64 = "Edm.Int64"
    Decimal = "Edm.Decimal"
    Double = "Edm.Double"
    Boolean = "Edm.Boolean"
    DateTimeOffset = "Edm.DateTimeOffset"
    Date = "Edm.Date"
    TimeOfDay = "Edm.TimeOfDay"
    Guid = "Edm.Guid"
    Binary = "Edm.Binary"
    GeographyPoint = "Edm.GeographyPoint"
    GeographyLineString = "Edm.GeographyLineString"
    GeographyPolygon = "Edm.GeographyPolygon"
    GeographyCollection = "Edm.GeographyCollection"
    GeometryPoint = "Edm.GeometryPoint"
    GeometryLineString = "Edm.GeometryLineString"
    GeometryPolygon = "Edm.GeometryPolygon"
    GeometryCollection = "Edm.GeometryCollection"


class Property:
    """Represents an OData property"""
    
    def __init__(
        self,
        name: str,
        edm_type: EdmType,
        nullable: bool = True,
        max_length: Optional[int] = None,
        precision: Optional[int] = None,
        scale: Optional[int] = None,
        default_value: Optional[Any] = None,
        is_key: bool = False,
    ):
        self.name = name
        self.edm_type = edm_type
        self.nullable = nullable
        self.max_length = max_length
        self.precision = precision
        self.scale = scale
        self.default_value = default_value
        self.is_key = is_key


class NavigationProperty:
    """Represents an OData navigation property"""
    
    def __init__(
        self,
        name: str,
        relationship: str,
        from_role: str,
        to_role: str,
        target_entity_type: str,
        is_collection: bool = False,
    ):
        self.name = name
        self.relationship = relationship
        self.from_role = from_role
        self.to_role = to_role
        self.target_entity_type = target_entity_type
        self.is_collection = is_collection


class EntityType:
    """Represents an OData entity type"""
    
    def __init__(
        self,
        name: str,
        namespace: str = "Default",
        base_type: Optional[str] = None,
        abstract: bool = False,
    ):
        self.name = name
        self.namespace = namespace
        self.base_type = base_type
        self.abstract = abstract
        self.properties: List[Property] = []
        self.navigation_properties: List[NavigationProperty] = []
        self.key_properties: List[str] = []
    
    def add_property(self, property: Property):
        """Add a property to the entity type"""
        self.properties.append(property)
        if property.is_key:
            self.key_properties.append(property.name)
    
    def add_navigation_property(self, nav_property: NavigationProperty):
        """Add a navigation property to the entity type"""
        self.navigation_properties.append(nav_property)
    
    @property
    def full_name(self) -> str:
        """Get the fully qualified name of the entity type"""
        return f"{self.namespace}.{self.name}"


class EntitySet:
    """Represents an OData entity set"""
    
    def __init__(
        self,
        name: str,
        entity_type: str,
        include_in_service_document: bool = True,
    ):
        self.name = name
        self.entity_type = entity_type
        self.include_in_service_document = include_in_service_document

