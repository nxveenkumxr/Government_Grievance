"""TiDB-compatible MySQL backend for Django SchemaEditor DDL execution."""

from django.db.backends.mysql.base import DatabaseWrapper as MySQLDatabaseWrapper
from django.db.backends.mysql.schema import DatabaseSchemaEditor as MySQLSchemaEditor


class TiDBSchemaEditor(MySQLSchemaEditor):
    """Split inline FK and UNIQUE constraints out of ADD COLUMN DDL for TiDB compatibility."""

    sql_create_column_inline_fk = None

    def __init__(self, connection, collect_sql=False, atomic=True):
        super().__init__(connection, collect_sql=collect_sql, atomic=atomic)
        self._defer_inline_unique = False

    def add_field(self, model, field):
        should_defer_unique = bool(
            field.unique
            and not field.primary_key
            and not (field.many_to_many and field.remote_field.through._meta.auto_created)
        )
        prev = self._defer_inline_unique
        self._defer_inline_unique = should_defer_unique
        try:
            super().add_field(model, field)
        finally:
            self._defer_inline_unique = prev

        if should_defer_unique and field.column:
            self.deferred_sql.append(self._create_unique_sql(model, [field]))

    def _iter_column_sql(
        self, column_db_type, params, model, field, field_db_params, include_default
    ):
        for token in super()._iter_column_sql(
            column_db_type, params, model, field, field_db_params, include_default
        ):
            if self._defer_inline_unique and token == "UNIQUE":
                continue
            yield token


class DatabaseWrapper(MySQLDatabaseWrapper):
    """MySQL wrapper using TiDBSchemaEditor for safe migrations on TiDB and MySQL."""

    SchemaEditorClass = TiDBSchemaEditor
