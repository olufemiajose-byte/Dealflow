import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { fileURLToPath, pathToFileURL } from "node:url";

import { build } from "esbuild";
import React from "react";
import { renderToStaticMarkup } from "react-dom/server";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const frontendDir = path.resolve(__dirname, "..");

async function loadPropertyPanels() {
  const outFile = path.join(frontendDir, `.property-panels-${process.pid}.mjs`);
  await build({
    entryPoints: [path.join(frontendDir, "src/components/PropertyPanels.tsx")],
    bundle: true,
    format: "esm",
    jsx: "automatic",
    external: ["react", "react/jsx-runtime", "react-dom"],
    outfile: outFile,
  });
  try {
    return await import(`${pathToFileURL(outFile).href}?t=${Date.now()}`);
  } finally {
    fs.rmSync(outFile, { force: true });
  }
}

test("Map overview screen renders live, demo, and unverified source statuses", async () => {
  const { PropertyOverviewPanel } = await loadPropertyPanels();

  const liveHtml = renderToStaticMarkup(
    React.createElement(PropertyOverviewPanel, {
      property: {
        apn: "55-66-77",
        acreage: 12.5,
        owner_name: "Acme Holdings LLC",
        assessed_value: 84000,
        legal_description: "Lot 4, Block B",
        data_source: "live",
      },
    })
  );
  assert.match(liveHtml, /Live DataTree/);
  assert.match(liveHtml, /Acme Holdings LLC/);
  assert.match(liveHtml, /Unavailable/);
  assert.doesNotMatch(liveHtml, /Demo data/);

  const demoHtml = renderToStaticMarkup(
    React.createElement(PropertyOverviewPanel, {
      property: {
        apn: "1234-56-78",
        owner_name: "Ellen R Prescott",
        data_source: "demo",
        data_source_note: "Demo data. Ownership, valuation, and legal details are simulated.",
        data_next_step: "Enable live DataTree (DATATREE_MOCK=false with DATATREE_API_KEY).",
      },
    })
  );
  assert.match(demoHtml, /Demo data/);
  assert.match(demoHtml, /simulated/i);
  assert.match(demoHtml, /Next step:.*DATATREE_API_KEY/);
});

test("Map environmental screen reports unavailable in live mode without fake flags", async () => {
  const { EnvironmentalPanel } = await loadPropertyPanels();

  const unavailableHtml = renderToStaticMarkup(
    React.createElement(EnvironmentalPanel, {
      env: {
        source: "unavailable",
        flood_zone: null,
        wetlands: null,
        slope_flag: null,
        utilities: {},
        notes: "Live environmental data is unavailable. DataTree property detail reports do not include verified FEMA flood, NWI wetlands, slope, or utility overlays.",
        next_step: "Verify FEMA flood panel, USFWS NWI wetlands overlay, USGS/county topography and slope, and utility availability with county Environmental Health before closing.",
      },
    })
  );
  assert.match(unavailableHtml, /Environmental unavailable/);
  assert.match(unavailableHtml, /Live environmental data is unavailable/);
  assert.match(unavailableHtml, /Next step:.*FEMA flood panel/);
  assert.doesNotMatch(unavailableHtml, /Flood X|Flood AE|No wetlands flag|Slope: gentle/);

  const partialManualHtml = renderToStaticMarkup(
    React.createElement(EnvironmentalPanel, {
      env: {
        source: "unverified",
        flood_zone: "AE",
        wetlands: null,
        slope_flag: null,
        notes: "Environmental fields on file are unverified manual entries.",
        next_step: "Confirm FEMA flood panel and USFWS NWI wetlands overlay.",
      },
    })
  );
  assert.match(partialManualHtml, /Unverified/);
  assert.match(partialManualHtml, /Flood AE/);
  assert.match(partialManualHtml, /Wetlands: unavailable/);
  assert.match(partialManualHtml, /Slope: unavailable/);
});

test("DealDetail property card surfaces property and environmental source status", async () => {
  const { DealPropertyCard } = await loadPropertyPanels();

  const html = renderToStaticMarkup(
    React.createElement(DealPropertyCard, {
      property: {
        apn: "55-66-77",
        acreage: 12.5,
        owner_name: "Acme Holdings LLC",
        assessed_value: 84000,
        flood_zone: null,
        wetlands: null,
        slope_flag: null,
        data_source: "live",
        environmental_source: "unavailable",
        environmental_notes: "Live environmental data is unavailable.",
        environmental_next_step: "Verify FEMA flood panel and county Environmental Health records.",
      },
    })
  );
  assert.match(html, /Live DataTree/);
  assert.match(html, /Environmental unavailable/);
  assert.match(html, /Next step:.*FEMA flood panel/);
  assert.match(html, /Unavailable/);
});
