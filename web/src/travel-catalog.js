// The A2UI basic catalog has no map element, so this catalog adds one on top of it.
import { Catalog } from '@a2ui/web_core';
import { basicCatalog } from '@a2ui/web_core/catalogs/basic/v1';
// web_core validates with the Zod 3 API.
import { z } from 'zod/v3';

export const TRAVEL_CATALOG_ID = 'https://github.com/jyje/pilot-a2ui-stacks/catalogs/travel/v1';

const RouteMapApi = {
  name: 'RouteMap',
  schema: z.object({
    label: z.string(),
    connect: z.boolean().optional(),
    stops: z.array(z.object({
      name: z.string(),
      lat: z.number().min(-90).max(90),
      lon: z.number().min(-180).max(180),
      day: z.number().int().min(1),
    }).strict()).min(1),
  }).strict(),
};

export const travelCatalog = new Catalog(
  TRAVEL_CATALOG_ID,
  '1.0',
  [...basicCatalog.components.values(), RouteMapApi],
  [...basicCatalog.functions.values()],
);
