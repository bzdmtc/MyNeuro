# Alembic 迁移

开发环境默认 `ZLR_DB_AUTO_CREATE=1` 自动建表；生产环境请设 `ZLR_DB_AUTO_CREATE=0`，只用迁移。

```powershell
cd web
..\.venv\Scripts\alembic upgrade head
```

生成新迁移：

```powershell
cd web
..\.venv\Scripts\alembic revision --autogenerate -m "add xxx"
```
