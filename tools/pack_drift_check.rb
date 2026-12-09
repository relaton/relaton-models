# frozen_string_literal: true

require "bundler/setup"
require_relative "pack_drift"

drifted = PackDrift.drifted
abort "styles: drifted from the engine: #{drifted.join(', ')}" unless drifted.empty?
puts "styles: OK (#{PackDrift::MAPPING.size} packs byte-identical to the engine)"
