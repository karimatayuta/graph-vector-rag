# Neo4j Graph RAG - Coding Guidelines

## Pydantic Model Field Formatting

When defining Pydantic model fields, follow this consistent style:

```python
# ✅ Correct - Parameters on same line
field_name: Optional[str] = Field(
    None, description="Field description"
)

# ✅ Correct - Multiple parameters on same line
field_name: str = Field(
    ..., description="Required field", min_length=1
)

# ✅ Correct - For very long descriptions that exceed line length limits
field_name: str = Field(
    ...,
    description="Very long description that would exceed reasonable line length "
    "limits and needs to be wrapped"
)

# ❌ Incorrect - Each parameter on separate line (unless necessary for length)
field_name: Optional[str] = Field(
    None,
    description="Field description",
)
```

**Key rules:**
1. `Field(` opens on the same line as the field name
2. First parameter and `description` should be on the same line when reasonable
3. Closing `)` should be on its own line
4. Only split parameters across lines when needed for length
