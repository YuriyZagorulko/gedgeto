<?php
/**
 * Configuration version manager.
 *
 * @package woof-by-category-pro
 */

namespace YourVendor\WoofByCategoryPro;

use WP_Error;

/**
 * Manages configuration schema versions, validation, and migrations.
 *
 * This class serves as the single location for:
 * - Determining the configuration version
 * - Validating supported versions
 * - Future schema migrations
 *
 * @class ConfigurationVersionManager
 */
class ConfigurationVersionManager {

	/**
	 * Current supported schema version.
	 *
	 * @var int
	 */
	const CURRENT_VERSION = 1;

	/**
	 * Minimum supported version for import.
	 *
	 * @var int
	 */
	const MIN_SUPPORTED_VERSION = 1;

	/**
	 * Plugin name used in exported metadata.
	 *
	 * @var string
	 */
	const PLUGIN_NAME = 'WOOF by Category Pro';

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
	 * Constructor.
	 *
	 * @param Main $main Plugin main instance.
	 */
	public function __construct( Main $main ) {
		$this->main = $main;
	}

	/**
	 * Get the current supported schema version.
	 *
	 * @return int
	 */
	public function get_current_version(): int {
		return self::CURRENT_VERSION;
	}

	/**
	 * Get the minimum supported version for imports.
	 *
	 * @return int
	 */
	public function get_min_supported_version(): int {
		return self::MIN_SUPPORTED_VERSION;
	}

	/**
	 * Check if a configuration version is supported.
	 *
	 * @param int $version Version number to check.
	 *
	 * @return bool True if supported.
	 */
	public function is_version_supported( int $version ): bool {
		return $version >= self::MIN_SUPPORTED_VERSION && $version <= self::CURRENT_VERSION;
	}

	/**
	 * Extract version from configuration data.
	 *
	 * Returns 1 (current version) if no version field is present,
	 * treating legacy files as Version 1 for backward compatibility.
	 *
	 * @param array $data Configuration data.
	 *
	 * @return int Configuration version.
	 */
	public function extract_version( array $data ): int {
		if ( ! isset( $data['version'] ) ) {
			return self::CURRENT_VERSION;
		}

		$version = (int) $data['version'];

		return $version > 0 ? $version : self::CURRENT_VERSION;
	}

	/**
	 * Validate the configuration version.
	 *
	 * @param array $data Configuration data.
	 *
	 * @return bool|WP_Error True if valid, WP_Error on failure.
	 */
	public function validate_version( array $data ) {
		$version = $this->extract_version( $data );

		if ( ! $this->is_version_supported( $version ) ) {
			return new WP_Error(
				'unsupported_version',
				sprintf(
					/* translators: %d: version number */
					__( 'Configuration schema version %d is not supported. Minimum supported version is %d.', 'woof-by-category-pro' ),
					$version,
					self::MIN_SUPPORTED_VERSION
				)
			);
		}

		return true;
	}

	/**
	 * Build export metadata envelope.
	 *
	 * @return array Metadata object with version, plugin, and exported_at.
	 */
	public function build_export_metadata(): array {
		return [
			'version'     => self::CURRENT_VERSION,
			'plugin'      => self::PLUGIN_NAME,
			'exported_at' => gmdate( 'Y-m-d\TH:i:s\Z' ),
		];
	}

	/**
	 * Normalize imported configuration to the current version.
	 *
	 * Currently all supported versions (only v1) use the same format,
	 * but this method provides a single migration point for future versions.
	 *
	 * @param array  $data    Configuration data.
	 * @param int    $version Detected version.
	 *
	 * @return array Normalized configuration data.
	 */
	public function normalize_configuration( array $data, int $version ): array {
		// Future migrations will be handled here.
		// For now, v1 is the current format so no transformation is needed.
		return $data;
	}

	/**
	 * Wrap export data with version metadata.
	 *
	 * Adds version, plugin, and exported_at fields to the exported JSON.
	 *
	 * @param array $export_data Raw export data.
	 *
	 * @return array Export data with metadata envelope.
	 */
	public function wrap_export_with_metadata( array $export_data ): array {
		return array_merge( $this->build_export_metadata(), $export_data );
	}

	/**
	 * Get validation errors from the last validation.
	 *
	 * @return array
	 */
	public function get_errors(): array {
		return $this->errors;
	}

	/**
	 * Clear validation errors.
	 */
	public function clear_errors(): void {
		$this->errors = [];
	}

	/**
	 * Add a validation error.
	 *
	 * @param string $error Error message.
	 */
	protected function add_error( string $error ): void {
		$this->errors[] = $error;
	}
}