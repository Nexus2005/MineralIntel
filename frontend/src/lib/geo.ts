/**
 * Geography for the maps, resolved once at module load.
 *
 * The atlas is bundled (world-atlas TopoJSON via topojson-client) and never
 * fetched at runtime, so a map cannot silently disagree with itself between
 * loads and needs no network. world-atlas identifies countries by ISO 3166-1
 * NUMERIC id while the ingested payloads carry ALPHA-2 codes, so
 * `./country-codes` supplies that mapping, and `shapesWithoutAtlasFeature`
 * reports codes that cannot be drawn instead of dropping them quietly.
 */
import { geoArea, geoCentroid, geoNaturalEarth1, geoPath } from "d3-geo";
import type { GeoPermissibleObjects } from "d3-geo";
import type { Feature, FeatureCollection, Geometry, Polygon } from "geojson";
import { feature } from "topojson-client";
import type { GeometryCollection, Topology } from "topojson-specification";

import countries110m from "world-atlas/countries-110m.json";
import land110m from "world-atlas/land-110m.json";

import { NUMERIC_TO_ISO2 } from "./country-codes";

export const MAP_WIDTH = 960;
export const MAP_HEIGHT = 470;

/** Antarctica is dropped: it carries no records and it squeezes every other
 *  country into the top third of the frame. */
const ANTARCTICA = "010";

type Atlas = Topology<{ [key: string]: GeometryCollection }>;

const world = countries110m as unknown as Atlas;
const land = land110m as unknown as Atlas;

const allFeatures = (
  feature(world, world.objects.countries) as unknown as FeatureCollection<Geometry>
).features;

const drawnFeatures = allFeatures.filter((f) => String(f.id) !== ANTARCTICA);

const projection = geoNaturalEarth1().fitExtent(
  [
    [10, 10],
    [MAP_WIDTH - 10, MAP_HEIGHT - 10],
  ],
  { type: "FeatureCollection", features: drawnFeatures } as GeoPermissibleObjects,
);

const toPath = geoPath(projection);

/**
 * Anchor point for a country label or bubble.
 *
 * A country whose territory is scattered (France, the Netherlands, the USA)
 * has an overall centroid that can land in open ocean, so the point is taken
 * from the single largest landmass instead.
 */
function labelPoint(f: Feature<Geometry>): [number, number] | null {
  let target: GeoPermissibleObjects = f as GeoPermissibleObjects;

  if (f.geometry.type === "MultiPolygon" && f.geometry.coordinates.length > 1) {
    let bestArea = -1;
    for (const ring of f.geometry.coordinates) {
      const candidate: Polygon = { type: "Polygon", coordinates: ring };
      const area = geoArea(candidate as GeoPermissibleObjects);
      if (area > bestArea) {
        bestArea = area;
        target = candidate as GeoPermissibleObjects;
      }
    }
  }

  const point = projection(geoCentroid(target));
  return point ? [point[0], point[1]] : null;
}

export interface CountryShape {
  /** ISO 3166-1 alpha-2 when the atlas id maps to one, otherwise null. */
  iso2: string | null;
  /** Natural Earth name; may be abbreviated ("Dem. Rep. Congo"). */
  atlasName: string;
  /** SVG path data in MAP_WIDTH x MAP_HEIGHT space. */
  path: string;
  /** Projected anchor point, or null when the shape has no drawable area. */
  point: [number, number] | null;
}

export const COUNTRY_SHAPES: CountryShape[] = drawnFeatures.flatMap((f) => {
  const path = toPath(f as GeoPermissibleObjects);
  if (!path) return [];
  const properties = (f.properties ?? {}) as { name?: string };
  return [
    {
      iso2: NUMERIC_TO_ISO2[String(f.id)] ?? null,
      atlasName: properties.name ?? String(f.id),
      path,
      point: labelPoint(f),
    },
  ];
});

/** Drawable countries, keyed by alpha-2. Codes absent here cannot be drawn. */
export const SHAPE_BY_ISO2 = new Map(
  COUNTRY_SHAPES.flatMap((shape) =>
    shape.iso2 ? ([[shape.iso2, shape]] as [string, CountryShape][]) : [],
  ),
);

/** Outline of the world's land, for decorative surfaces. */
export const LAND_PATH = toPath(
  feature(land, land.objects.land) as unknown as GeoPermissibleObjects,
) ?? "";

const displayNames =
  typeof Intl !== "undefined" && "DisplayNames" in Intl
    ? new Intl.DisplayNames(["en"], { type: "region" })
    : null;

/** English country name for an alpha-2 code, falling back to the atlas name. */
export function countryName(iso2: string): string {
  try {
    const named = displayNames?.of(iso2);
    if (named && named !== iso2) return named;
  } catch {
    // An unknown region subtag throws; fall through to the atlas name.
  }
  return SHAPE_BY_ISO2.get(iso2)?.atlasName ?? iso2;
}

/** Which of the given codes have no shape in the bundled atlas. */
export function shapelessCodes(codes: string[]): string[] {
  return codes.filter((code) => !SHAPE_BY_ISO2.has(code));
}
