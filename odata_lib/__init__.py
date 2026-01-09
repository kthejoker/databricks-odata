"""
OData v4 Library for SQLAlchemy Integration

This library provides functionality to expose SQLAlchemy models as OData entities
and build OData v4 compliant API services.
"""

from .entity_model import EntityType, EntitySet, Property, NavigationProperty
from .metadata import MetadataBuilder, generate_metadata
from .query import ODataQuery, QueryOptions
from .service import ODataService

__all__ = [
    'EntityType',
    'EntitySet',
    'Property',
    'NavigationProperty',
    'MetadataBuilder',
    'generate_metadata',
    'ODataQuery',
    'QueryOptions',
    'ODataService',
]

