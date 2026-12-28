# 中国食物营养成分数据库

[在线查询](https://wentdog994-ops.github.io/China-Food-Composition-Database/) · [AI 查询指南](AI_QUERY.md) · [分类目录](categories/index.md) · [名称索引](index.txt) · [下载 SQLite](food.sqlite3)

数据来源于《中国食物成分表》标准版第六版第一、二册，部分数值经校订。不同样品和各专项表分别列示。

按名称查找后打开对应的 TXT 或 JSON。使用数值前请确认单位、计量基准和百分比分母。微量、未检出、未检测和空白均不等于零。

```sql
SELECT food_code, food_name, sample_id, field_name, value, unit, basis, status
FROM food_search
WHERE (food_code = '043215' OR aliases LIKE '%蛇豆%')
  AND field_name = '钾';
```

本地更新时使用 Python 3.10 或更高版本，在仓库根目录运行 `python3 export_static.py`。脚本只读打开 SQLite，生成并校验静态文件。
