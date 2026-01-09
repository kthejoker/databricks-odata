"""
OData Metadata (CSDL) Generation

Generates OData metadata documents in CSDL XML format.
"""

from typing import List, Dict, Optional
from xml.etree.ElementTree import Element, SubElement, tostring
from xml.dom import minidom

from .entity_model import EntityType, EntitySet


class MetadataBuilder:
    """Builds OData metadata documents"""
    
    def __init__(self, namespace: str = "Default", container_name: str = "Container"):
        self.namespace = namespace
        self.container_name = container_name
        self.entity_types: Dict[str, EntityType] = {}
        self.entity_sets: Dict[str, EntitySet] = {}
    
    def add_entity_type(self, entity_type: EntityType):
        """Add an entity type to the metadata"""
        self.entity_types[entity_type.full_name] = entity_type
    
    def add_entity_set(self, entity_set: EntitySet, entity_type: EntityType):
        """Add an entity set to the metadata"""
        self.entity_sets[entity_set.name] = entity_set
        # Ensure the entity type is also added
        if entity_type.full_name not in self.entity_types:
            self.add_entity_type(entity_type)
    
    def generate_xml(self) -> str:
        """Generate CSDL XML metadata document"""
        # Create root element
        edmx = Element(
            "edmx:Edmx",
            {
                "xmlns:edmx": "http://docs.oasis-open.org/odata/ns/edmx",
                "Version": "4.01"
            }
        )
        
        # DataServices element
        data_services = SubElement(edmx, "edmx:DataServices")
        schema = SubElement(
            data_services,
            "Schema",
            {
                "xmlns": "http://docs.oasis-open.org/odata/ns/edm",
                "Namespace": self.namespace
            }
        )
        
        # Add entity types
        for entity_type in self.entity_types.values():
            self._add_entity_type_to_schema(schema, entity_type)
        
        # Add entity container
        container = SubElement(schema, "EntityContainer", {"Name": self.container_name})
        
        # Add entity sets
        for entity_set in self.entity_sets.values():
            entity_set_elem = SubElement(
                container,
                "EntitySet",
                {
                    "Name": entity_set.name,
                    "EntityType": entity_set.entity_type
                }
            )
        
        # Convert to pretty XML string
        rough_string = tostring(edmx, encoding='unicode')
        reparsed = minidom.parseString(rough_string)
        return reparsed.toprettyxml(indent="  ")
    
    def _add_entity_type_to_schema(self, schema: Element, entity_type: EntityType):
        """Add an entity type element to the schema"""
        entity_type_elem = SubElement(
            schema,
            "EntityType",
            {"Name": entity_type.name}
        )
        
        if entity_type.base_type:
            entity_type_elem.set("BaseType", entity_type.base_type)
        
        if entity_type.abstract:
            entity_type_elem.set("Abstract", "true")
        
        # Add key
        if entity_type.key_properties:
            key_elem = SubElement(entity_type_elem, "Key")
            for key_prop in entity_type.key_properties:
                prop_ref = SubElement(key_elem, "PropertyRef")
                prop_ref.set("Name", key_prop)
        
        # Add properties
        for prop in entity_type.properties:
            prop_elem = SubElement(
                entity_type_elem,
                "Property",
                {
                    "Name": prop.name,
                    "Type": prop.edm_type.value,
                    "Nullable": str(prop.nullable).lower()
                }
            )
            
            if prop.max_length is not None:
                prop_elem.set("MaxLength", str(prop.max_length))
            
            if prop.precision is not None:
                prop_elem.set("Precision", str(prop.precision))
            
            if prop.scale is not None:
                prop_elem.set("Scale", str(prop.scale))
            
            if prop.default_value is not None:
                prop_elem.set("DefaultValue", str(prop.default_value))
        
        # Add navigation properties
        for nav_prop in entity_type.navigation_properties:
            nav_elem = SubElement(
                entity_type_elem,
                "NavigationProperty",
                {
                    "Name": nav_prop.name,
                    "Type": f"Collection({nav_prop.target_entity_type})" if nav_prop.is_collection else nav_prop.target_entity_type,
                    "Partner": nav_prop.name  # Simplified - in real implementation, would need bidirectional mapping
                }
            )


def generate_metadata(
    entity_types: List[EntityType],
    entity_sets: List[EntitySet],
    namespace: str = "Default",
    container_name: str = "Container",
) -> str:
    """
    Generate OData metadata XML from entity types and sets
    
    Args:
        entity_types: List of EntityType instances
        entity_sets: List of EntitySet instances
        namespace: OData namespace
        container_name: Entity container name
    
    Returns:
        CSDL XML string
    """
    builder = MetadataBuilder(namespace, container_name)
    
    # Create a mapping of entity type full names to entity types
    entity_type_map = {et.full_name: et for et in entity_types}
    
    # Add entity sets and their corresponding entity types
    for entity_set in entity_sets:
        entity_type = entity_type_map.get(entity_set.entity_type)
        if entity_type:
            builder.add_entity_set(entity_set, entity_type)
    
    return builder.generate_xml()

