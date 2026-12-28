# 中国食物营养成分数据库

[下载 SQLite 数据库](food.sqlite3) · 数据来源为《中国食物成分表》标准版第六版第一、二册，含项目估算值。

下载后可用 SQLite 打开，查询 `food_search`。食物编码按文本读取，保留前导零。不同样品分开记录。

```sql
SELECT food_code, food_name, sample_id, field_name, value, unit, basis, status
FROM food_search
WHERE (food_code = '043215' OR aliases LIKE '%蛇豆%')
  AND field_name = '钾';
```

`value` 为含量，`unit` 为单位，`basis` 为计量基准，百分比的分母见 `denominator`。空值的含义见 `status`，不能按零计算。标有“参考”“仅科研”或“份量待核”的数据请注意适用范围。
