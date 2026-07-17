<?php

/*
|--------------------------------------------------------------------------
| WooCommerce Category Export
|--------------------------------------------------------------------------
|
| Назначение:
|   Экспортирует все категории товаров WooCommerce (taxonomy: product_cat)
|   в JSON-файл для использования импортирующими скриптами.
|
| Для каждой категории сохраняются:
|   - ID категории
|   - ID родительской категории
|   - Название
|   - Slug
|   - Количество товаров
|   - Полный путь категории
|
| Пример:
|
| {
|     "id": 18,
|     "parent_id": 15,
|     "name": "Жорсткі диски для серверів",
|     "slug": "server-hard-drives",
|     "count": 23,
|     "path": "Накопичувачі > Жорсткі диски для серверів"
| }
|
| Файл используется Python-скриптом импорта для:
|   - проверки существования категорий в WooCommerce;
|   - предотвращения создания новых категорий при импорте;
|   - записи отсутствующих категорий в unknown_categories.txt;
|   - привязки товаров только к существующим категориям.
|
| Запуск:
|   php export_woocommerce_categories.php
|
| Результат:
|   woocommerce_categories.json
|
|--------------------------------------------------------------------------
*/

require_once __DIR__ . '/wp-load.php';

$terms = get_terms([
    'taxonomy'   => 'product_cat',
    'hide_empty' => false,
]);

if (is_wp_error($terms)) {
    die($terms->get_error_message());
}

$result = [];

function get_category_path($term)
{
    $parts = [];

    while ($term && $term->parent) {
        $parts[] = $term->name;
        $term = get_term($term->parent, 'product_cat');
    }

    if ($term) {
        $parts[] = $term->name;
    }

    return implode(' > ', array_reverse($parts));
}

foreach ($terms as $term) {

    $result[] = [
        'id' => (int)$term->term_id,
        'parent_id' => (int)$term->parent,
        'name' => $term->name,
        'slug' => $term->slug,
        'count' => (int)$term->count,
        'path' => get_category_path($term),
    ];
}

usort($result, function($a, $b) {
    return strcmp($a['path'], $b['path']);
});

file_put_contents(
    __DIR__ . '/woocommerce_categories.json',
    json_encode(
        $result,
        JSON_PRETTY_PRINT |
        JSON_UNESCAPED_UNICODE |
        JSON_UNESCAPED_SLASHES
    )
);

echo "Done.\n";
echo "Exported categories: " . count($result) . PHP_EOL;
echo "File: woocommerce_categories.json\n";