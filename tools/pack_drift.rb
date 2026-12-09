# frozen_string_literal: true

require "net/http"
require "uri"

# Pack drift gate (relaton-models#90, open question 5): the canonical
# citation style instances in citation/styles/ must stay byte-identical to
# the executable ports the relaton-render engine ships (lib/relaton/render/
# iso690/styles/ on relaton/relaton@main). Drift means one side moved
# without the other — fail with the drifted pack names.
#
# `author-date.yml` is iso-690's executable port (different name); every
# other pack maps 1:1. The engine copy is fetched from
# raw.githubusercontent.com at the default branch.
module PackDrift
  ENGINE_RAW = "https://raw.githubusercontent.com/relaton/relaton/main/" \
               "lib/relaton/render/iso690/styles".freeze
  # canonical file => engine port file
  MAPPING = {
    "apa.yml" => "apa.yml",
    "author-date.yml" => "author-date.yml",
    "chicago.yml" => "chicago.yml",
    "ieee-sa.yml" => "ieee-sa.yml",
    # iso-690's executable port is the author-date pack
    "iso-690.yml" => "author-date.yml",
    "jis-en.yml" => "jis-en.yml",
    "jis-ja.yml" => "jis-ja.yml",
    "lncs.yml" => "lncs.yml",
    "mla.yml" => "mla.yml",
  }.freeze

  module_function

  def fetch(url)
    uri = URI(url)
    Net::HTTP.start(uri.host, uri.port, use_ssl: true) do |http|
      req = Net::HTTP::Get.new(uri)
      req["User-Agent"] = "relaton-models pack-drift gate"
      res = http.request(req)
      raise "HTTP #{res.code} for #{url}" unless res.is_a?(Net::HTTPSuccess)

      # raw serves UTF-8 bytes untagged (ASCII-8BIT); the comparison
      # against the UTF-8 files needs the encoding declared, or Ruby's ==
      # fails on identical non-ASCII bytes across encodings
      res.body.dup.force_encoding(Encoding::UTF_8)
    end
  end

  def drifted
    pairs = MAPPING.map do |canonical, port|
      [canonical, fetch("#{ENGINE_RAW}/#{port}")]
    end
    # raw.githubusercontent serves per-CDN-node and can answer stale for a
    # moment; a drifted pack is re-fetched once before the gate fails.
    first = differing(pairs)
    return [] if first.empty?

    pairs = MAPPING.map do |canonical, port|
      [canonical, fetch("#{ENGINE_RAW}/#{port}")]
    end
    differing(pairs)
  end

  def differing(pairs)
    pairs.filter_map do |canonical, engine|
      raise "the engine pack #{canonical}'s port is unreachable" if engine.nil?

      mine = File.read(File.join("citation", "styles", canonical))
      next canonical if mine != engine

      nil
    end
  end
end
