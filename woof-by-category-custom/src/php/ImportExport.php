<?php
/**
 * Import / Export handler class.
 *
 * @package woof-by-category-pro
 */

namespace YourVendor\WoofByCategoryPro;

use WP_Error;

/**
 * Handles import and export of category filter configuration.
 *
 * @class ImportExport
 */
class ImportExport {

	/**
	 * Option name for automatic backup.
	 *
	 * @var string
	 */
	const BACKUP_OPTION_NAME = 'woof_by_category_settings_backup';

	/**
	 * Main plugin instance.
	 *
	 * @var Main
	 */
	private $main;

	/**
	 * Validation errors collection.
	 *
	 * @var array
	 */
	private $errors = [];

	/**
	 * Global filters extracted from import data.
	 *
	 * @var array
	 */
	private $imported_global_filters = [];

	/**
	 * Constructor.
	 *
	 * @param Main $main Plugin main instance.
	 */
	public function __construct( Main $main ) {
		$this->main = $main;
	}

	/**
	 * Handle the import action.
	 *
	 * Processes the uploaded JSON file, validates it, and if valid,
	 * creates a backup and replaces the current configuration.
	 *
	 * @return array{
	 *     success: bool,
	 *     message: string,
	 *     details?: array,
	 *     errors?: array
	 * }
	 */
	public function handle_import(): array {
		$this->errors                  = [];
		$this->imported_global_filters = [];

		// Verify nonce.
		if ( ! isset( $_POST['wbc_import_nonce'] ) || ! wp_verify_nonce( sanitize_key( $_POST['wbc_import_nonce'] ), 'wbc_import_action' ) ) {
			return [
				'success' => false,
				'message' => __( 'Security check failed. Please try again.', 'woof-by-category-pro' ),
			];
		}

		// Check capability.
		if ( ! current_user_can( 'manage_options' ) ) {
			return [
				'success' => false,
				'message' => __( 'You do not have sufficient permissions to perform this action.', 'woof-by-category-pro' ),
			];
		}

		// Check file upload.
		if ( ! isset( $_FILES['wbc_import_file'] ) || UPLOAD_ERR_NO_FILE === $_FILES['wbc_import_file']['error'] ) {
			return [
				'success' => false,
				'message' => __( 'Please select a file to upload.', 'woof-by-category-pro' ),
			];
		}

		$file = $_FILES['wbc_import_file'];

		// Validate upload error.
		if ( UPLOAD_ERR_OK !== $file['error'] ) {
			return [
				'success' => false,
				'message' => __( 'File upload error.', 'woof-by-category-pro' ),
			];
		}

		// Validate file extension.
		$extension = strtolower( pathinfo( $file['name'], PATHINFO_EXTENSION ) );
		if ( 'json' !== $extension ) {
			return [
				'success' => false,
				'message' => __( 'Only JSON files are allowed.', 'woof-by-category-pro' ),
			];
		}

		// Read file contents.
		$json_content = file_get_contents( $file['tmp_name'] );
		if ( false === $json_content ) {
			return [
				'success' => false,
				'message' => __( 'Could not read the uploaded file.', 'woof-by-category-pro' ),
			];
		}

		// Validate JSON.
		$data = $this->validate_json( $json_content );
		if ( null === $data ) {
			return [
				'success' => false,
				'message' => __( 'Validation failed.', 'woof-by-category-pro' ),
				'errors'  => $this->errors,
			];
		}

		// Normalise data: handle both old format (flat categories) and new format (with global_filters).
		$data_without_global = $this->normalise_import_format( $data );
		if ( null === $data_without_global ) {
			return [
				'success' => false,
				'message' => __( 'Validation failed.', 'woof-by-category-pro' ),
				'errors'  => $this->errors,
			];
		}

		// Validate structure and data.
		if ( ! $this->validate_data( $data_without_global ) ) {
			return [
				'success' => false,
				'message' => __( 'Validation failed.', 'woof-by-category-pro' ),
				'errors'  => $this->errors,
			];
		}

		// Convert to plugin's internal format.
		$internal_data = $this->convert_to_internal_format( $data_without_global );

		// Create automatic backup (backup includes both category settings and global filters).
		$this->create_backup();

		// Save the new configuration atomically.
		$this->save_configuration( $internal_data );

		// Save global filters if present in import.
		if ( $this->imported_global_filters_found() ) {
			$this->save_global_filters();
		}

		$category_count = count( $data_without_global );
		$filter_count   = $this->count_filters( $data_without_global );
		$details        = [
			/* translators: %d: number of categories */
			'categories' => sprintf( __( 'Imported categories: %d', 'woof-by-category-pro' ), $category_count ),
			/* translators: %d: number of filters */
			'filters'    => sprintf( __( 'Imported filters: %d', 'woof-by-category-pro' ), $filter_count ),
		];

		if ( ! empty( $this->imported_global_filters ) ) {
			$details['global_filters'] = sprintf(
				/* translators: %d: number of global filters */
				__( 'Global filters: %d', 'woof-by-category-pro' ),
				count( $this->imported_global_filters )
			);
		}

		return [
			'success' => true,
			'message' => __( 'Import completed successfully.', 'woof-by-category-pro' ),
			'details' => $details,
		];
	}

	/**
	 * Check if global filters were found in the import data.
	 *
	 * @return bool
	 */
	private function imported_global_filters_found(): bool {
		// The array should be non-empty. This was set during normalise_import_format.
		return is_array( $this->imported_global_filters );
	}

	/**
	 * Save imported global filters to the separate option.
	 */
	private function save_global_filters(): void {
		$this->main->set_global_filters( $this->imported_global_filters );
	}

	/**
	 * Normalise the import data format.
	 *
	 * Supports both the new format (with global_filters + categories keys)
	 * and the old flat format for backward compatibility.
	 *
	 * @param array $data Decoded JSON data.
	 *
	 * @return array|null Category data (without global_filters) or null on failure.
	 */
	private function normalise_import_format( array $data ): ?array {
		// Check if this is the new format with 'global_filters' and/or 'categories' keys.
		if ( isset( $data['global_filters'] ) || isset( $data['categories'] ) ) {
			// Extract global filters.
			if ( isset( $data['global_filters'] ) ) {
				if ( ! is_array( $data['global_filters'] ) ) {
					$this->errors[] = __( '"global_filters" must be an array.', 'woof-by-category-pro' );
					return null;
				}

				// Validate each global filter (they can be any taxonomy, not just pa_ attributes).
				if ( ! $this->validate_global_filters( $data['global_filters'] ) ) {
					return null;
				}

				$this->imported_global_filters = $data['global_filters'];
			} else {
				$this->imported_global_filters = [];
			}

			// Extract categories.
			if ( ! isset( $data['categories'] ) || ! is_array( $data['categories'] ) || empty( $data['categories'] ) ) {
				$this->errors[] = __( 'The "categories" property is missing or empty.', 'woof-by-category-pro' );
				return null;
			}

			return $data['categories'];
		}

		// Old format: flat object of categories.
		$this->imported_global_filters = [];
		return $data;
	}

	/**
	 * Validate global filters.
	 *
	 * Global filters can be any taxonomy (e.g., "product_cat", "price")
	 * and do not require the "pa_" prefix. They must exist as a taxonomy
	 * and have no duplicates.
	 *
	 * @param array $filters List of global filter slugs.
	 *
	 * @return bool True if all filters are valid.
	 */
	private function validate_global_filters( array $filters ): bool {
		$is_valid = true;
		$seen     = [];

		foreach ( $filters as $index => $filter ) {
			// Must be a string.
			if ( ! is_string( $filter ) ) {
				$this->errors[] = sprintf(
					/* translators: %d: filter index */
					__( 'Global filter at position %d must be a string.', 'woof-by-category-pro' ),
					$index
				);
				$is_valid = false;
				continue;
			}

			// Check for duplicates.
			if ( in_array( $filter, $seen, true ) ) {
				$this->errors[] = sprintf(
					/* translators: %s: filter name */
					__( 'Global filter: duplicate filter "%s".', 'woof-by-category-pro' ),
					$filter
				);
				$is_valid = false;
				continue;
			}
			$seen[] = $filter;

			// Must exist as a taxonomy (any taxonomy, not just pa_ attributes).
			$taxonomy = get_taxonomy( $filter );
			if ( ! $taxonomy ) {
				// Also check if it's a pa_ attribute via WooCommerce.
				if ( 0 === strpos( $filter, 'pa_' ) ) {
					$attribute_name = substr( $filter, 3 );
					$attribute_taxonomies = wc_get_attribute_taxonomies();
					$found = false;
					foreach ( $attribute_taxonomies as $attr ) {
						if ( $attr->attribute_name === $attribute_name ) {
							$found = true;
							break;
						}
					}
					if ( ! $found ) {
						$this->errors[] = sprintf(
							/* translators: %s: filter name */
							__( 'Global filter: unknown filter "%s". This taxonomy does not exist.', 'woof-by-category-pro' ),
							$filter
						);
						$is_valid = false;
					}
				} else {
					$this->errors[] = sprintf(
						/* translators: %s: filter name */
						__( 'Global filter: unknown filter "%s". This taxonomy does not exist.', 'woof-by-category-pro' ),
						$filter
					);
					$is_valid = false;
				}
			}
		}

		return $is_valid;
	}

	/**
	 * Validate JSON string.
	 *
	 * @param string $json_content Raw JSON string.
	 *
	 * @return array|null Decoded data on success, null on failure.
	 */
	private function validate_json( string $json_content ): ?array {
		// Check UTF-8 validity.
		if ( ! mb_check_encoding( $json_content, 'UTF-8' ) ) {
			$this->errors[] = __( 'The file is not valid UTF-8.', 'woof-by-category-pro' );
			return null;
		}

		// Decode JSON.
		$data = json_decode( $json_content, true );

		if ( JSON_ERROR_NONE !== json_last_error() ) {
			$this->errors[] = sprintf(
				/* translators: %s: JSON error message */
				__( 'Invalid JSON: %s', 'woof-by-category-pro' ),
				json_last_error_msg()
			);
			return null;
		}

		// Root element must be an object.
		if ( ! is_array( $data ) ) {
			$this->errors[] = __( 'Root element must be a JSON object.', 'woof-by-category-pro' );
			return null;
		}

		// Check for empty object.
		if ( empty( $data ) ) {
			$this->errors[] = __( 'The JSON object is empty. At least one category is required.', 'woof-by-category-pro' );
			return null;
		}

		return $data;
	}

	/**
	 * Validate the structure and data of the imported configuration.
	 *
	 * @param array $data Decoded JSON data.
	 *
	 * @return bool True if valid, false otherwise.
	 */
	private function validate_data( array $data ): bool {
		$is_valid = true;

		foreach ( $data as $slug => $category ) {
			// Validate category object structure.
			if ( ! $this->validate_category_structure( $slug, $category ) ) {
				$is_valid = false;
				continue;
			}

			// Validate category exists in WooCommerce.
			if ( ! $this->validate_category_exists( $slug, $category ) ) {
				$is_valid = false;
			}

			// Validate filters.
			if ( ! $this->validate_filters( $slug, $category['filters'] ) ) {
				$is_valid = false;
			}
		}

		return $is_valid;
	}

	/**
	 * Validate the structure of a single category entry.
	 *
	 * @param string $slug     Category slug.
	 * @param mixed  $category Category data.
	 *
	 * @return bool True if valid.
	 */
	private function validate_category_structure( string $slug, $category ): bool {
		$is_valid = true;

		if ( ! is_array( $category ) ) {
			$this->errors[] = sprintf(
				/* translators: %s: category slug */
				__( 'Category "%s": value must be an object.', 'woof-by-category-pro' ),
				$slug
			);
			return false;
		}

		$required_props = [ 'category_name', 'parent', 'filters' ];
		foreach ( $required_props as $prop ) {
			if ( ! array_key_exists( $prop, $category ) ) {
				$this->errors[] = sprintf(
					/* translators: 1: category slug, 2: property name */
					__( 'Category "%1$s": missing required property "%2$s".', 'woof-by-category-pro' ),
					$slug,
					$prop
				);
				$is_valid = false;
			}
		}

		// Validate filters is an array.
		if ( array_key_exists( 'filters', $category ) && ! is_array( $category['filters'] ) ) {
			$this->errors[] = sprintf(
				/* translators: %s: category slug */
				__( 'Category "%s": "filters" must be an array.', 'woof-by-category-pro' ),
				$slug
			);
			$is_valid = false;
		}

		return $is_valid;
	}

	/**
	 * Validate that a category exists in WooCommerce.
	 *
	 * @param string $slug     Category slug.
	 * @param array  $category Category data.
	 *
	 * @return bool True if category exists.
	 */
	private function validate_category_exists( string $slug, array $category ): bool {
		$term = get_term_by( 'slug', $slug, 'product_cat' );

		if ( ! $term ) {
			$this->errors[] = sprintf(
				/* translators: %s: category slug */
				__( 'Unknown category: "%s". This category does not exist in WooCommerce.', 'woof-by-category-pro' ),
				$slug
			);
			return false;
		}

		return true;
	}

	/**
	 * Validate filters for a category.
	 *
	 * @param string $slug    Category slug.
	 * @param array  $filters List of filter strings.
	 *
	 * @return bool True if all filters are valid.
	 */
	private function validate_filters( string $slug, array $filters ): bool {
		$is_valid    = true;
		$seen        = [];

		foreach ( $filters as $index => $filter ) {
			// Must be a string.
			if ( ! is_string( $filter ) ) {
				$this->errors[] = sprintf(
					/* translators: 1: category slug, 2: filter index */
					__( 'Category "%1$s": filter at position %2$d must be a string.', 'woof-by-category-pro' ),
					$slug,
					$index
				);
				$is_valid = false;
				continue;
			}

			// Must start with pa_.
			if ( 0 !== strpos( $filter, 'pa_' ) ) {
				$this->errors[] = sprintf(
					/* translators: 1: category slug, 2: filter name */
					__( 'Category "%1$s": filter "%2$s" must start with "pa_".', 'woof-by-category-pro' ),
					$slug,
					$filter
				);
				$is_valid = false;
				continue;
			}

			// Check for duplicates within the same category.
			if ( in_array( $filter, $seen, true ) ) {
				$this->errors[] = sprintf(
					/* translators: 1: category slug, 2: filter name */
					__( 'Category "%1$s": duplicate filter "%2$s".', 'woof-by-category-pro' ),
					$slug,
					$filter
				);
				$is_valid = false;
				continue;
			}
			$seen[] = $filter;

			// Must exist as a WooCommerce global attribute.
			if ( ! $this->validate_attribute_exists( $filter ) ) {
				$this->errors[] = sprintf(
					/* translators: 1: category slug, 2: attribute name */
					__( 'Category "%1$s": unknown attribute "%2$s". This attribute does not exist in WooCommerce.', 'woof-by-category-pro' ),
					$slug,
					$filter
				);
				$is_valid = false;
			}
		}

		return $is_valid;
	}

	/**
	 * Validate that a WooCommerce global attribute exists.
	 *
	 * @param string $attribute Attribute name (e.g., "pa_brand").
	 *
	 * @return bool True if attribute exists.
	 */
	private function validate_attribute_exists( string $attribute ): bool {
		// Strip pa_ prefix to get the attribute name.
		$attribute_name = substr( $attribute, 3 );

		// Check using WooCommerce taxonomy.
		$taxonomy_name = wc_attribute_taxonomy_name( $attribute_name );
		$taxonomy      = get_taxonomy( $taxonomy_name );

		if ( $taxonomy ) {
			return true;
		}

		// Also check via wc_get_attribute_taxonomies for global attributes.
		$attribute_taxonomies = wc_get_attribute_taxonomies();
		foreach ( $attribute_taxonomies as $attr ) {
			if ( $attr->attribute_name === $attribute_name ) {
				return true;
			}
		}

		return false;
	}

	/**
	 * Convert the imported data format to the plugin's internal format.
	 *
	 * The plugin stores data as a sequential array of groups, each with:
	 * - category (slug)
	 * - filters (array)
	 *
	 * @param array $data Imported data in the external format.
	 *
	 * @return array Internal format data.
	 */
	private function convert_to_internal_format( array $data ): array {
		$internal = [];

		foreach ( $data as $slug => $category ) {
			$internal[] = [
				'category' => $slug,
				'filters'  => $category['filters'],
			];
		}

		return $internal;
	}

	/**
	 * Create an automatic backup of the current configuration.
	 */
	private function create_backup(): void {
		$current_settings = get_option( Main::OPTION_NAME, [] );
		update_option( self::BACKUP_OPTION_NAME, $current_settings, false );
	}

	/**
	 * Save the new configuration atomically.
	 *
	 * Uses the plugin's existing option name and bypasses the merge filter
	 * to ensure a complete replacement.
	 *
	 * @param array $data Internal format data to save.
	 */
	private function save_configuration( array $data ): void {
		// Remove the merge filter to ensure full replacement.
		remove_filter(
			'pre_update_option_' . Main::OPTION_NAME,
			[ $this->main, 'merge_category_settings' ],
			10
		);

		update_option( Main::OPTION_NAME, $data );

		// Re-add the filter for normal operations.
		add_filter(
			'pre_update_option_' . Main::OPTION_NAME,
			[ $this->main, 'merge_category_settings' ],
			10,
			2
		);
	}

	/**
	 * Count total filters across all categories.
	 *
	 * @param array $data Imported data.
	 *
	 * @return int Total filter count.
	 */
	private function count_filters( array $data ): int {
		$count = 0;

		foreach ( $data as $category ) {
			if ( isset( $category['filters'] ) && is_array( $category['filters'] ) ) {
				$count += count( $category['filters'] );
			}
		}

		return $count;
	}

	/**
	 * Handle the export action.
	 *
	 * Generates a JSON file from the current configuration and sends it
	 * as a download.
	 */
	public function handle_export(): void {
		// Verify nonce.
		if ( ! isset( $_GET['wbc_export_nonce'] ) || ! wp_verify_nonce( sanitize_key( $_GET['wbc_export_nonce'] ), 'wbc_export_action' ) ) {
			wp_die( esc_html__( 'Security check failed. Please try again.', 'woof-by-category-pro' ) );
		}

		// Check capability.
		if ( ! current_user_can( 'manage_options' ) ) {
			wp_die( esc_html__( 'You do not have sufficient permissions to perform this action.', 'woof-by-category-pro' ) );
		}

		$settings = get_option( Main::OPTION_NAME, [] );

		if ( empty( $settings ) ) {
			wp_die( esc_html__( 'No configuration to export.', 'woof-by-category-pro' ) );
		}

		// Convert internal format to export format.
		$export_data = $this->convert_to_export_format( $settings );

		// Send JSON file.
		$filename = 'category_filters_export_' . gmdate( 'Y-m-d' ) . '.json';

		header( 'Content-Type: application/json; charset=utf-8' );
		header( 'Content-Disposition: attachment; filename="' . $filename . '"' );
		header( 'Cache-Control: no-cache, no-store, must-revalidate' );
		header( 'Pragma: no-cache' );
		header( 'Expires: 0' );

		// phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped
		echo wp_json_encode( $export_data, JSON_PRETTY_PRINT | JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES );
		exit;
	}

	/**
	 * Convert internal plugin format to the export JSON format.
	 *
	 * Always exports using the new format with "global_filters" and "categories" keys.
	 *
	 * @param array $settings Internal settings array.
	 *
	 * @return array Export format data.
	 */
	private function convert_to_export_format( array $settings ): array {
		$global_filters = $this->main->get_global_filters();
		$categories     = [];

		foreach ( $settings as $group ) {
			if ( ! isset( $group['category'] ) ) {
				continue;
			}

			$slug = $group['category'];

			// Skip Default configuration (no longer supported).
			if ( '*' === $slug ) {
				continue;
			}

			// Get category name and parent.
			$category_name = '';
			$parent        = '';

			if ( '/' === $slug ) {
				$category_name = __( 'Shop Page', 'woof-by-category-pro' );
				$parent        = '';
			} else {
				$term = get_term_by( 'slug', $slug, 'product_cat' );
				if ( $term ) {
					$category_name = $term->name;
					if ( $term->parent ) {
						$parent_term = get_term( $term->parent, 'product_cat' );
						$parent      = $parent_term ? $parent_term->slug : '';
					}
				} else {
					$category_name = $slug;
				}
			}

			$categories[ $slug ] = [
				'category_name' => $category_name,
				'parent'        => $parent,
				'filters'       => isset( $group['filters'] ) && is_array( $group['filters'] ) ? array_values( $group['filters'] ) : [],
			];
		}

		return [
			'global_filters' => $global_filters,
			'categories'     => $categories,
		];
	}

	/**
	 * Serve the example JSON file for download.
	 */
	public function download_example(): void {
		// Verify nonce.
		if ( ! isset( $_GET['wbc_example_nonce'] ) || ! wp_verify_nonce( sanitize_key( $_GET['wbc_example_nonce'] ), 'wbc_example_action' ) ) {
			wp_die( esc_html__( 'Security check failed. Please try again.', 'woof-by-category-pro' ) );
		}

		// Check capability.
		if ( ! current_user_can( 'manage_options' ) ) {
			wp_die( esc_html__( 'You do not have sufficient permissions to perform this action.', 'woof-by-category-pro' ) );
		}

		$example_file = constant( 'WBC_PRO_PATH' ) . '/examples/category_filters.example.json';

		if ( ! file_exists( $example_file ) ) {
			wp_die( esc_html__( 'Example file not found.', 'woof-by-category-pro' ) );
		}

		$filename = 'category_filters.example.json';

		header( 'Content-Type: application/json; charset=utf-8' );
		header( 'Content-Disposition: attachment; filename="' . $filename . '"' );
		header( 'Cache-Control: no-cache, no-store, must-revalidate' );
		header( 'Pragma: no-cache' );
		header( 'Expires: 0' );

		// phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped
		readfile( $example_file );
		exit;
	}

	/**
	 * Render the Import / Export tab content.
	 */
	public function render_import_export_page(): void {
		$import_result = null;

		// Handle import form submission.
		if ( isset( $_POST['wbc_import_submit'] ) ) {
			$import_result = $this->handle_import();
		}

		?>

		<?php if ( $import_result ) : ?>
			<?php if ( $import_result['success'] ) : ?>
				<div class="notice notice-success is-dismissible">
					<p><strong><?php echo esc_html( $import_result['message'] ); ?></strong></p>
					<?php if ( isset( $import_result['details'] ) ) : ?>
						<ul>
							<?php foreach ( $import_result['details'] as $detail ) : ?>
								<li><?php echo esc_html( $detail ); ?></li>
							<?php endforeach; ?>
						</ul>
					<?php endif; ?>
				</div>
			<?php else : ?>
				<div class="notice notice-error is-dismissible">
					<p><strong><?php echo esc_html( $import_result['message'] ); ?></strong></p>
					<?php if ( ! empty( $import_result['errors'] ) ) : ?>
						<ul>
							<?php foreach ( $import_result['errors'] as $error ) : ?>
								<li><?php echo esc_html( $error ); ?></li>
							<?php endforeach; ?>
						</ul>
					<?php endif; ?>
				</div>
			<?php endif; ?>
		<?php endif; ?>

		<div class="wbc-ie-columns">
			<div class="wbc-ie-col wbc-ie-col-import">
				<div class="wbc-ie-card">
					<h3><?php echo esc_html( __( 'Import Configuration', 'woof-by-category-pro' ) ); ?></h3>
					<p class="description">
						<?php echo esc_html( __( 'Upload a JSON configuration file to replace the current category filter settings. The configuration will be validated before any changes are applied.', 'woof-by-category-pro' ) ); ?>
					</p>

					<form method="POST" action="" enctype="multipart/form-data">
						<?php wp_nonce_field( 'wbc_import_action', 'wbc_import_nonce' ); ?>
						<table class="form-table">
							<tr>
								<th scope="row">
									<label for="wbc_import_file"><?php echo esc_html( __( 'JSON File', 'woof-by-category-pro' ) ); ?></label>
								</th>
								<td>
									<input type="file" id="wbc_import_file" name="wbc_import_file" accept=".json" required>
								</td>
							</tr>
						</table>
						<?php submit_button( __( 'Import', 'woof-by-category-pro' ), 'primary', 'wbc_import_submit' ); ?>
					</form>
				</div>

				<div class="wbc-ie-card">
					<h3><?php echo esc_html( __( 'Expected JSON Format', 'woof-by-category-pro' ) ); ?></h3>
					<p class="description">
						<?php echo esc_html( __( 'The JSON file must have the following structure. Each key is a category slug, and the value is an object with "category_name", "parent", and "filters" properties.', 'woof-by-category-pro' ) ); ?>
					</p>
					<pre class="wbc-json-example"><?php
					$example_file = constant( 'WBC_PRO_PATH' ) . '/examples/category_filters.example.json';
					if ( file_exists( $example_file ) ) {
						echo esc_html( file_get_contents( $example_file ) );
					}
					?></pre>
					<p>
						<a href="<?php echo esc_url( wp_nonce_url( add_query_arg( 'wbc_action', 'download_example' ), 'wbc_example_action', 'wbc_example_nonce' ) ); ?>" class="button">
							<?php echo esc_html( __( 'Download Example JSON', 'woof-by-category-pro' ) ); ?>
						</a>
					</p>
				</div>
			</div>

			<div class="wbc-ie-col wbc-ie-col-export">
				<div class="wbc-ie-card">
					<h3><?php echo esc_html( __( 'Export Configuration', 'woof-by-category-pro' ) ); ?></h3>
					<p class="description">
						<?php echo esc_html( __( 'Download the current category filter configuration as a JSON file. The exported file can be used to restore the configuration later or on another site.', 'woof-by-category-pro' ) ); ?>
					</p>
					<p>
						<a href="<?php echo esc_url( wp_nonce_url( add_query_arg( 'wbc_action', 'export' ), 'wbc_export_action', 'wbc_export_nonce' ) ); ?>" class="button button-primary">
							<?php echo esc_html( __( 'Export Configuration', 'woof-by-category-pro' ) ); ?>
						</a>
					</p>
				</div>
			</div>
		</div>
		<?php
	}
}