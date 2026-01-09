"""
OData Query Options Parser and Executor

Parses and executes OData query options like $filter, $select, $orderby, $top, $skip, etc.
"""

from typing import Optional, List, Dict, Any, Callable
from urllib.parse import unquote
from sqlalchemy.orm import Query, joinedload, selectinload
from sqlalchemy import and_, or_, not_, func, desc, asc
from sqlalchemy.sql import operators
import re


class QueryOptions:
    """Container for parsed OData query options"""
    
    def __init__(self):
        self.filter: Optional[str] = None
        self.select: Optional[List[str]] = None
        self.expand: Optional[List[str]] = None
        self.orderby: Optional[List[str]] = None
        self.top: Optional[int] = None
        self.skip: Optional[int] = None
        self.count: bool = False
        self.search: Optional[str] = None
    
    @classmethod
    def from_query_params(cls, params: Dict[str, Any]) -> 'QueryOptions':
        """Parse query options from request query parameters"""
        options = cls()
        
        if '$filter' in params:
            options.filter = unquote(params['$filter'])
        
        if '$select' in params:
            options.select = [s.strip() for s in params['$select'].split(',')]
        
        if '$expand' in params:
            options.expand = [e.strip() for e in params['$expand'].split(',')]
        
        if '$orderby' in params:
            options.orderby = [o.strip() for o in params['$orderby'].split(',')]
        
        if '$top' in params:
            try:
                options.top = int(params['$top'])
            except (ValueError, TypeError):
                pass
        
        if '$skip' in params:
            try:
                options.skip = int(params['$skip'])
            except (ValueError, TypeError):
                pass
        
        if '$count' in params:
            options.count = params['$count'].lower() == 'true'
        
        if '$search' in params:
            options.search = unquote(params['$search'])
        
        return options


class ODataQuery:
    """OData query parser and executor for SQLAlchemy"""
    
    def __init__(self, query: Query, model_class):
        self.query = query
        self.model_class = model_class
    
    def apply_options(self, options: QueryOptions) -> Query:
        """Apply OData query options to a SQLAlchemy query"""
        query = self.query
        
        # Apply $filter
        if options.filter:
            query = self._apply_filter(query, options.filter)
        
        # Apply $orderby
        if options.orderby:
            query = self._apply_orderby(query, options.orderby)
        
        # Apply $select (column selection)
        if options.select:
            query = self._apply_select(query, options.select)
        
        # Apply $expand (eager loading of navigation properties)
        if options.expand:
            query = self._apply_expand(query, options.expand)
        
        # Apply $skip
        if options.skip:
            query = query.offset(options.skip)
        
        # Apply $top
        if options.top:
            query = query.limit(options.top)
        
        # Note: $search would require additional implementation
        # $search needs full-text search capabilities
        
        return query
    
    def _apply_filter(self, query: Query, filter_expr: str) -> Query:
        """Apply $filter expression to query"""
        try:
            condition = self._parse_filter_expression(filter_expr)
            if condition is not None:
                return query.filter(condition)
        except Exception as e:
            # In production, should raise proper OData error
            raise ValueError(f"Invalid filter expression: {e}")
        return query
    
    def _parse_filter_expression(self, expr: str):
        """Parse OData $filter expression into SQLAlchemy condition"""
        # This is a simplified parser - a full implementation would need
        # a proper expression parser for OData filter syntax
        
        # Handle parentheses and logical operators
        expr = expr.strip()
        
        # Remove outer parentheses if present
        while expr.startswith('(') and expr.endswith(')'):
            # Check if it's balanced
            depth = 0
            balanced = True
            for i, char in enumerate(expr):
                if char == '(':
                    depth += 1
                elif char == ')':
                    depth -= 1
                    if depth == 0 and i < len(expr) - 1:
                        balanced = False
                        break
            if balanced:
                expr = expr[1:-1].strip()
            else:
                break
        
        # Handle logical operators first (they have lower precedence)
        # Split by ' or ' first (lower precedence than ' and ')
        if ' or ' in expr.lower():
            # Find ' or ' that's not inside parentheses
            parts = []
            current = ""
            depth = 0
            for i in range(len(expr)):
                if expr[i] == '(':
                    depth += 1
                    current += expr[i]
                elif expr[i] == ')':
                    depth -= 1
                    current += expr[i]
                elif depth == 0 and expr[i:i+4].lower() == ' or ':
                    parts.append(current.strip())
                    current = ""
                    i += 3  # Skip ' or '
                else:
                    current += expr[i]
            if current:
                parts.append(current.strip())
            
            if len(parts) > 1:
                conditions = [self._parse_filter_expression(p) for p in parts]
                return or_(*[c for c in conditions if c is not None])
        
        # Split by ' and '
        if ' and ' in expr.lower():
            parts = []
            current = ""
            depth = 0
            for i in range(len(expr)):
                if expr[i] == '(':
                    depth += 1
                    current += expr[i]
                elif expr[i] == ')':
                    depth -= 1
                    current += expr[i]
                elif depth == 0 and expr[i:i+5].lower() == ' and ':
                    parts.append(current.strip())
                    current = ""
                    i += 4  # Skip ' and '
                else:
                    current += expr[i]
            if current:
                parts.append(current.strip())
            
            if len(parts) > 1:
                conditions = [self._parse_filter_expression(p) for p in parts]
                return and_(*[c for c in conditions if c is not None])
        
        # Parse comparison operators
        # Handle string values (with quotes)
        string_patterns = [
            (r'(\w+)\s+eq\s+\'([^\']+)\'', lambda m: self._get_column(m.group(1)) == m.group(2)),
            (r'(\w+)\s+ne\s+\'([^\']+)\'', lambda m: self._get_column(m.group(1)) != m.group(2)),
            (r'(\w+)\s+gt\s+\'([^\']+)\'', lambda m: self._get_column(m.group(1)) > m.group(2)),
            (r'(\w+)\s+ge\s+\'([^\']+)\'', lambda m: self._get_column(m.group(1)) >= m.group(2)),
            (r'(\w+)\s+lt\s+\'([^\']+)\'', lambda m: self._get_column(m.group(1)) < m.group(2)),
            (r'(\w+)\s+le\s+\'([^\']+)\'', lambda m: self._get_column(m.group(1)) <= m.group(2)),
        ]
        
        for pattern, handler in string_patterns:
            match = re.search(pattern, expr, re.IGNORECASE)
            if match:
                return handler(match)
        
        # Handle numeric values
        numeric_patterns = [
            (r'(\w+)\s+eq\s+(-?\d+\.?\d*)', lambda m: self._get_column(m.group(1)) == float(m.group(2)) if '.' in m.group(2) else int(m.group(2))),
            (r'(\w+)\s+ne\s+(-?\d+\.?\d*)', lambda m: self._get_column(m.group(1)) != float(m.group(2)) if '.' in m.group(2) else int(m.group(2))),
            (r'(\w+)\s+gt\s+(-?\d+\.?\d*)', lambda m: self._get_column(m.group(1)) > float(m.group(2)) if '.' in m.group(2) else int(m.group(2))),
            (r'(\w+)\s+ge\s+(-?\d+\.?\d*)', lambda m: self._get_column(m.group(1)) >= float(m.group(2)) if '.' in m.group(2) else int(m.group(2))),
            (r'(\w+)\s+lt\s+(-?\d+\.?\d*)', lambda m: self._get_column(m.group(1)) < float(m.group(2)) if '.' in m.group(2) else int(m.group(2))),
            (r'(\w+)\s+le\s+(-?\d+\.?\d*)', lambda m: self._get_column(m.group(1)) <= float(m.group(2)) if '.' in m.group(2) else int(m.group(2))),
        ]
        
        for pattern, handler in numeric_patterns:
            match = re.search(pattern, expr, re.IGNORECASE)
            if match:
                return handler(match)
        
        # Handle contains (substring)
        contains_pattern = r'(\w+)\s+contains\s+(\'[^\']+\'|"[^"]+")'
        match = re.search(contains_pattern, expr, re.IGNORECASE)
        if match:
            value = match.group(2).strip('\'"')
            return self._get_column(match.group(1)).contains(value)
        
        # Handle startswith
        startswith_pattern = r'startswith\s*\(\s*(\w+)\s*,\s*(\'[^\']+\'|"[^"]+")\s*\)'
        match = re.search(startswith_pattern, expr, re.IGNORECASE)
        if match:
            value = match.group(2).strip('\'"')
            return self._get_column(match.group(1)).like(f"{value}%")
        
        # Handle endswith
        endswith_pattern = r'endswith\s*\(\s*(\w+)\s*,\s*(\'[^\']+\'|"[^"]+")\s*\)'
        match = re.search(endswith_pattern, expr, re.IGNORECASE)
        if match:
            value = match.group(2).strip('\'"')
            return self._get_column(match.group(1)).like(f"%{value}")
        
        # If no pattern matches, return None (no filter applied)
        return None
    
    def _get_column(self, prop_name: str):
        """Get SQLAlchemy column from property name"""
        if hasattr(self.model_class, prop_name):
            return getattr(self.model_class, prop_name)
        raise ValueError(f"Property '{prop_name}' not found on model")
    
    def _apply_orderby(self, query: Query, orderby_list: List[str]) -> Query:
        """Apply $orderby to query"""
        order_clauses = []
        
        for order_expr in orderby_list:
            # Handle "asc" or "desc" suffix
            parts = order_expr.strip().rsplit(' ', 1)
            prop_name = parts[0]
            direction = parts[1].lower() if len(parts) > 1 else 'asc'
            
            try:
                column = self._get_column(prop_name)
                if direction == 'desc':
                    order_clauses.append(desc(column))
                else:
                    order_clauses.append(asc(column))
            except ValueError:
                # Skip invalid properties
                continue
        
        if order_clauses:
            return query.order_by(*order_clauses)
        
        return query
    
    def _apply_select(self, query: Query, select_list: List[str]) -> Query:
        """Apply $select to query (select specific columns)"""
        columns = []
        for prop_name in select_list:
            try:
                column = self._get_column(prop_name)
                columns.append(column)
            except ValueError:
                # Skip invalid properties
                continue
        
        if columns:
            # Note: This changes the query to return tuples instead of model instances
            # In a full implementation, you'd want to handle this more carefully
            return query.with_entities(*columns)
        
        return query
    
    def _apply_expand(self, query: Query, expand_list: List[str]) -> Query:
        """Apply $expand to query (eager load navigation properties)"""
        for nav_prop_name in expand_list:
            nav_prop_name = nav_prop_name.strip()
            try:
                # Check if this is a navigation property (relationship)
                if hasattr(self.model_class, nav_prop_name):
                    relationship = getattr(self.model_class, nav_prop_name)
                    # Check if it's a relationship property
                    if hasattr(relationship, 'property') and hasattr(relationship.property, 'mapper'):
                        # Use joinedload for eager loading
                        query = query.options(joinedload(relationship))
            except (AttributeError, ValueError):
                # Skip invalid navigation properties
                continue
        
        return query

