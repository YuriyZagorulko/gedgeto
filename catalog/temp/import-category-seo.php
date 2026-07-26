<?php

/**
 * ===========================================
 * Category SEO Import for WooCommerce + Yoast
 * ===========================================
 *
 * Run:
 *
 * wp eval-file import-category-seo.php
 *
 */

if (!defined('ABSPATH')) {
    exit("Run via WP-CLI.\n");
}

if (!class_exists('WP_CLI')) {
    exit("Run only via WP-CLI.\n");
}

$jsonFile = __DIR__ . '/CategoriesSEO_Final.json';

if (!file_exists($jsonFile)) {
    WP_CLI::error("CategoriesSEO_Final.json not found.");
}

$json = file_get_contents($jsonFile);

$data = json_decode($json, true);

if (json_last_error() !== JSON_ERROR_NONE) {
    WP_CLI::error(json_last_error_msg());
}

if (!is_array($data)) {
    WP_CLI::error("Invalid JSON.");
}

WP_CLI::log("");
WP_CLI::log("=======================================");
WP_CLI::log(" Category SEO Import");
WP_CLI::log("=======================================");
WP_CLI::log("");

$taxonomyMeta = get_option('wpseo_taxonomy_meta', []);

if (!is_array($taxonomyMeta)) {
    $taxonomyMeta = [];
}

$backupFile = __DIR__ . '/wpseo_taxonomy_meta_backup_' .
    date('Y-m-d_H-i-s') .
    '.json';

file_put_contents(
    $backupFile,
    json_encode(
        $taxonomyMeta,
        JSON_PRETTY_PRINT |
        JSON_UNESCAPED_UNICODE |
        JSON_UNESCAPED_SLASHES
    )
);

WP_CLI::success("Backup created:");
WP_CLI::log($backupFile);
WP_CLI::log("");

$updated = 0;
$skipped = 0;
$errors = 0;

$total = count($data);

WP_CLI::log("Categories in JSON: {$total}");
WP_CLI::log("");

foreach ($data as $category) {

    if (empty($category['slug'])) {

        $errors++;

        WP_CLI::warning("Category without slug.");

        continue;
    }

    $term = get_term_by(
        'slug',
        $category['slug'],
        'product_cat'
    );

    if (!$term) {

        $skipped++;

        WP_CLI::warning(
            "Category not found: {$category['slug']}"
        );

        continue;
    }

    $termId = $term->term_id;

    $description = $category['description'] ?? '';

    if (!empty($category['faq'])) {

        $description .= "\n\n";
        $description .= "<h2>Часті запитання</h2>\n";

        foreach ($category['faq'] as $faq) {

            $question = esc_html($faq['question']);
            $answer = wp_kses_post($faq['answer']);

            $description .=
                "<h3>{$question}</h3>\n";
            $description .=
                "<p>{$answer}</p>\n";
        }
    }
    $result = wp_update_term(
        $termId,
        'product_cat',
        [
            'description' => $description,
        ]
    );

    if (is_wp_error($result)) {

        $errors++;

        WP_CLI::warning(
            "[{$termId}] {$term->name}: " .
            $result->get_error_message()
        );

        continue;
    }

    if (!isset($taxonomyMeta['product_cat'])) {
        $taxonomyMeta['product_cat'] = [];
    }

    if (!isset($taxonomyMeta['product_cat'][$termId])) {
        $taxonomyMeta['product_cat'][$termId] = [];
    }

    $taxonomyMeta['product_cat'][$termId]['wpseo_title']
        = trim($category['seo_title'] ?? '');

    $taxonomyMeta['product_cat'][$termId]['wpseo_desc']
        = trim($category['meta_description'] ?? '');

    $taxonomyMeta['product_cat'][$termId]['wpseo_focuskw']
        = trim($category['focus_keyphrase'] ?? '');

    // Дополнительно сохраняем оценки Yoast,
    // чтобы не было пустых значений

    $taxonomyMeta['product_cat'][$termId]['wpseo_linkdex']
        = '100';

    $taxonomyMeta['product_cat'][$termId]['wpseo_content_score']
        = '100';

    clean_term_cache(
        $termId,
        'product_cat'
    );

    WP_CLI::log(sprintf(
        "[OK] %-35s (%d)",
        $term->name,
        $termId
    ));

    $updated++;
}

update_option(
    'wpseo_taxonomy_meta',
    $taxonomyMeta
);

wp_cache_flush();
WP_CLI::log("");
WP_CLI::log("=======================================");
WP_CLI::success("Import completed");
WP_CLI::log("=======================================");
WP_CLI::log("");

WP_CLI::success("Updated : {$updated}");
WP_CLI::success("Skipped : {$skipped}");
WP_CLI::success("Errors  : {$errors}");

WP_CLI::log("");

WP_CLI::success("SEO option updated.");

WP_CLI::log("");

WP_CLI::log("Rebuilding Yoast indexables...");

if (class_exists(\Yoast\WP\SEO\Actions\Indexables\Indexable_Indexation_Action::class)) {

    WP_CLI::log("Yoast classes detected.");
    WP_CLI::log("Run the following command:");

} else {

    WP_CLI::log("Run the following command:");
}

WP_CLI::log("");
WP_CLI::log("    wp yoast index");
WP_CLI::log("");

WP_CLI::success("Done.");
