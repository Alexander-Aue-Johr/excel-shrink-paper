/* Targeted comparisons operate on the same live workbook as their height checks. */
(function (root) {
  'use strict';

  /** Read live worksheet properties without activating sheets or rendering images. */
  async function worksheetInventory(context) {
    context.workbook.load('name');
    const worksheets = context.workbook.worksheets;
    worksheets.load('items/name,items/position,items/visibility');
    await context.sync();

    const inspected = worksheets.items.map(sheet => {
      const used = sheet.visibility === 'VeryHidden'
        ? sheet.getUsedRangeOrNullObject(false)
        : null;
      // Include formatting in this emptiness observation; values-only is weaker.
      if (used) used.load('address');
      const shapes = used ? sheet.shapes.getCount() : null;
      const charts = used ? sheet.charts.getCount() : null;
      return {sheet, used, shapes, charts};
    });
    if (inspected.some(item => item.used)) await context.sync();

    return {
      version: 1,
      complete: true,
      collection: 'Excel.Workbook.worksheets',
      workbook_name: context.workbook.name,
      count: inspected.length,
      items: inspected.map(({sheet, used, shapes, charts}) => ({
        name: sheet.name,
        position: sheet.position,
        visibility: sheet.visibility,
        used_range: used ? {
          includes_formatting: true,
          is_null: used.isNullObject,
          address: used.isNullObject ? null : used.address,
        } : null,
        drawing_objects: used ? {shapes: shapes.value, charts: charts.value} : null,
      })),
    };
  }

  async function measureHeights(command, office) {
    const started = performance.now();
    const measuredOffice = async action => {
      if (performance.now() - started > command.budget_ms) {
        throw new Error('Targeted height measurement deadline exceeded; coverage is incomplete');
      }
      return office(action);
    };
    const runs = await CaptureGeometry.readHeightSpans(measuredOffice, command.sheet, command.spans);
    return {runs, elapsed_ms: performance.now() - started, complete: true};
  }

  /** Queue geometry together, then render only nonempty ranges in one image sync. */
  async function captureRanges(context, command) {
    const started = performance.now();
    const requests = command.kind === 'capture_many' ? command.ranges : [command];
    const megapixels = command.batch_megapixels ?? 32;
    if (!Number.isInteger(megapixels) || megapixels < 32 || megapixels > 256) {
      throw new Error('Capture package budget must be 32..256 MP');
    }
    if (!Array.isArray(requests) || requests.length < 1 || requests.length > 64 ||
        requests.some(item => typeof item.range !== 'string' || !item.range)) {
      throw new Error('Capture batch requires 1..64 ranges');
    }
    const worksheet = context.workbook.worksheets.getItem(command.sheet);
    const gridlines = await CaptureGridlines.hide(context, worksheet);
    const loaded = requests.map(request => {
      const range = worksheet.getRange(request.range);
      range.load('top,left,width,height');
      const core = request.comparison_core_range ? worksheet.getRange(request.comparison_core_range) : null;
      if (core) core.load('top,left,width,height');
      return {request, range, core};
    });
    await context.sync();
    const geometryMs = performance.now() - started;
    let pixels = 0;
    const captures = loaded.map(({request, range, core}) => {
      const geometry = {top: range.top, left: range.left, width: range.width, height: range.height};
      if (core) geometry.comparison_core = {top: core.top, left: core.left, width: core.width, height: core.height};
      if (![geometry.top, geometry.left, geometry.width, geometry.height]
          .every(value => Number.isFinite(value) && value >= 0)) {
        throw new Error('Invalid measured capture geometry');
      }
      const empty = range.width === 0 || range.height === 0;
      if (!empty) pixels += (Math.ceil(range.width * 2) + 2) * (Math.ceil(range.height * 2) + 2);
      return {request, range, geometry, empty};
    });
    // Individual exports keep their native image limits. This allowance bounds
    // the sum of independently rendered images waiting in one synchronization.
    if (requests.length > 1 && pixels > megapixels * 1000000) throw new Error('Capture batch exceeds the combined pixel budget');
    const renderStarted = performance.now();
    const images = captures.map(item => item.empty ? null : item.range.getImage());
    if (images.some(Boolean)) await context.sync();
    const result = captures.map((item, index) => item.empty
      ? {range: item.request.range, non_rendering: true, reason: 'zero-area-range', geometry: item.geometry}
      : {range: item.request.range, image_base64: images[index].value, geometry: item.geometry});
    return {images: result, gridlines, timings_ms: {
      geometry_ms: geometryMs, render_ms: performance.now() - renderStarted,
    }};
  }

  /** Diagnostic exports never qualify an object or replace a worksheet capture. */
  async function diagnoseShapeImages(command, office) {
    const objects = await office(async context => {
      const shapes = context.workbook.worksheets.getItem(command.sheet).shapes;
      shapes.load('items/name,items/type,items/top,items/left,items/width,items/height,items/rotation');
      await context.sync();
      if (shapes.items.length > 32) throw new Error('Shape diagnosis exceeds 32 objects');
      return shapes.items.map((shape, index) => ({
        index, name: shape.name, kind: shape.type, rotation: shape.rotation,
        geometry: {top: shape.top, left: shape.left, width: shape.width, height: shape.height},
      }));
    });
    let encodedBytes = 0;
    for (const object of objects) {
      const {top, left, width, height} = object.geometry;
      const finite = [top, left, width, height].every(Number.isFinite);
      if (!finite || width < 0 || height < 0 ||
          Math.max(width, height) * (96 / 72) > 30000 || width * height * (96 / 72) ** 2 > 32000000) {
        object.export = {status: 'not_attempted', reason: 'invalid-or-oversized-geometry'};
        continue;
      }
      if (encodedBytes >= 32 * 1024 * 1024) {
        object.export = {status: 'not_attempted', reason: 'diagnostic-encoded-byte-budget'};
        continue;
      }
      try {
        const image = await office(async context => {
          const shape = context.workbook.worksheets.getItem(command.sheet).shapes.getItemAt(object.index);
          shape.load('name,top,left,width,height,rotation');
          await context.sync();
          if (shape.name !== object.name || shape.rotation !== object.rotation ||
              ['top', 'left', 'width', 'height'].some(key => shape[key] !== object.geometry[key])) {
            throw new Error('Shape identity or geometry changed during diagnosis');
          }
          const result = shape.getAsImage(Excel.PictureFormat.png);
          await context.sync();
          if (typeof result.value !== 'string' || result.value.length === 0) {
            throw new Error('Shape export returned no image');
          }
          return result.value;
        });
        if (image.length > 8 * 1024 * 1024 || encodedBytes + image.length > 32 * 1024 * 1024) {
          object.export = {status: 'not_retained', reason: 'diagnostic-encoded-byte-budget', encoded_bytes: image.length};
          continue;
        }
        encodedBytes += image.length;
        object.export = {status: 'exported', image_base64: image};
      } catch (error) {
        object.export = {status: 'failed', code: String(error.code || ''),
          message: String(error.message || error).slice(0, 2048)};
      }
    }
    return {diagnostic_only: true, coverage_qualified: false, objects};
  }

  /** Render the complete parent group only after native ancestry and live geometry agree. */
  async function captureChartGroup(context, command) {
    const descriptor = command.group_capture;
    if (!descriptor || descriptor.version !== 1 || descriptor.chart_name !== command.chart ||
        !Number.isSafeInteger(descriptor.native_pid) || descriptor.native_pid <= 0 ||
        !Number.isSafeInteger(descriptor.native_started_ms) || descriptor.native_started_ms <= 0 ||
        !Array.isArray(descriptor.chain) || descriptor.chain.length < 2 || descriptor.chain.length > 16) {
      throw new Error('Missing qualified native chart-group ancestry');
    }
    const ids = new Set();
    descriptor.chain.forEach((shape, index) => {
      const expectedType = index === 0 ? 3 : 6; // Native msoChart and msoGroup.
      const expectedChild = index === descriptor.chain.length - 1 ? 0 : -1;
      if (!shape || typeof shape.name !== 'string' || !shape.name.length ||
          !Number.isSafeInteger(shape.id) || shape.id <= 0 || ids.has(shape.id) ||
          shape.type !== expectedType || shape.child !== expectedChild || shape.visible !== -1 ||
          !['top', 'left', 'width', 'height', 'rotation'].every(key => Number.isFinite(shape[key])) ||
          shape.width <= 0 || shape.height <= 0 || shape.rotation !== 0) {
        throw new Error('Unsupported or ambiguous native chart-group ancestry');
      }
      ids.add(shape.id);
    });
    if (descriptor.chain[0].name !== command.chart) throw new Error('Native chart identity changed');
    const nativeRoot = descriptor.chain[descriptor.chain.length - 1];
    const pixelsPerPoint = 96 / 72;
    const maximumImagePixels = 32000000;
    const maximumImageEdge = 30000;
    if (Math.max(nativeRoot.width, nativeRoot.height) * pixelsPerPoint > maximumImageEdge ||
        nativeRoot.width * nativeRoot.height * pixelsPerPoint ** 2 > maximumImagePixels) {
      throw new Error('Parent-group image exceeds its capture budget');
    }
    const shape = context.workbook.worksheets.getItem(command.sheet).shapes.getItem(nativeRoot.name);
    shape.load('name,type,top,left,width,height,rotation');
    await context.sync();
    // Native COM uses single-precision positions; Office.js exposes double precision.
    const geometryTolerancePoints = 0.01;
    if (shape.name !== nativeRoot.name || shape.type !== 'Group' || shape.rotation !== 0 ||
        ['top', 'left', 'width', 'height'].some(key =>
          !Number.isFinite(shape[key]) || Math.abs(shape[key] - nativeRoot[key]) > geometryTolerancePoints)) {
      throw new Error('Live parent-group identity or geometry differs from native ancestry');
    }
    const image = shape.getAsImage(Excel.PictureFormat.png);
    await context.sync();
    if (typeof image.value !== 'string' || image.value.length === 0) {
      throw new Error('Parent-group export returned no image');
    }
    const observedRoot = {
      name: shape.name, type: shape.type, rotation: shape.rotation,
      top: shape.top, left: shape.left, width: shape.width, height: shape.height,
    };
    return {
      image_base64: image.value,
      geometry: {
        top: shape.top, left: shape.left, width: shape.width, height: shape.height,
        export_method: 'officejs-parent-group-v1',
        group_capture: {
          version: 1, chart_name: command.chart,
          native_pid: descriptor.native_pid, native_started_ms: descriptor.native_started_ms,
          native_chain: descriptor.chain, observed_root: observedRoot,
        },
      },
    };
  }

  /** Execute one bounded operation; save/rebuild never replace a missing response with success. */
  async function run(command, office, reportProgress = () => {}) {
    if (command.kind === 'heights') return measureHeights(command, office);
    if (command.kind === 'reference_objects' && command.diagnostic_images === true) {
      return diagnoseShapeImages(command, office);
    }
    return office(async context => {
      if (command.kind === 'worksheet_inventory') return worksheetInventory(context);
      if (command.kind === 'capture_chart' && command.group_capture !== undefined) {
        return captureChartGroup(context, command);
      }
      if (command.kind === 'measure_batch') {
        const started = performance.now();
        if (!Array.isArray(command.ranges) || command.ranges.length < 1 || command.ranges.length > 4096 ||
            command.ranges.some(address => typeof address !== 'string' || !address)) {
          throw new Error('Geometry batch requires 1..4096 range addresses');
        }
        const sheet = context.workbook.worksheets.getItem(command.sheet);
        const ranges = command.ranges.map(address => {
          const range = sheet.getRange(address);
          range.load('top,left,width,height');
          return range;
        });
        await context.sync();
        return {timings_ms: {geometry_ms: performance.now() - started}, ranges: ranges.map((range, index) => ({
          range: command.ranges[index],
          top: range.top, left: range.left, width: range.width, height: range.height
        }))};
      }
      if (command.kind === 'save' || command.kind === 'recalculate') {
        let rebuildEvidence = null;
        if (command.kind === 'recalculate') {
          const timeoutSeconds = Number(command.timeout_seconds ?? 120);
          if (!Number.isFinite(timeoutSeconds) || timeoutSeconds <= 0) {
            throw new Error('Invalid rebuild timeout');
          }
          reportProgress('rebuild_dispatch');
          context.workbook.application.calculate(Excel.CalculationType.fullRebuild);
          // Observe the state after calculate in the same queued Office batch.
          context.workbook.application.load('calculationState');
          await context.sync();
          const stateFromDispatch = context.workbook.application.calculationState;
          const completedInDispatchBatch = stateFromDispatch === Excel.CalculationState.done;
          const calculationStarted = Date.now();
          let observationCount = 1;
          let lastReportedState = stateFromDispatch;
          let lastReportedAt = calculationStarted;
          let maxSyncMs = 0;
          const deadline = calculationStarted + timeoutSeconds * 1000;
          let pendingSince = stateFromDispatch === Excel.CalculationState.pending ? calculationStarted : null;
          let lastStateObservedAt = calculationStarted;
          reportProgress('rebuild_waiting_for_calculation', {
            calculation_state: String(stateFromDispatch),
            observation_count: observationCount,
            calculation_elapsed_ms: 0,
            state_sample_origin: 'calculate_batch'
          });
          while (!completedInDispatchBatch) {
            context.workbook.application.load('calculationState');
            const syncStarted = Date.now();
            await context.sync();
            const state = context.workbook.application.calculationState;
            const observedAt = Date.now();
            const syncMs = observedAt - syncStarted;
            maxSyncMs = Math.max(maxSyncMs, syncMs);
            observationCount++;
            if (state === Excel.CalculationState.done) break;
            if (state !== lastReportedState || observedAt - lastReportedAt >= 5000) {
              reportProgress('rebuild_waiting_for_calculation', {
                calculation_state: String(state),
                observation_count: observationCount,
                calculation_elapsed_ms: observedAt - calculationStarted,
                last_sync_ms: syncMs,
                max_sync_ms: maxSyncMs
              });
              lastReportedState = state;
              lastReportedAt = observedAt;
            }
            if (state === Excel.CalculationState.pending) {
              // Opening another workbook can block Office.js; that gap is not observed idle time.
              if (pendingSince === null || lastStateObservedAt === null ||
                  observedAt - lastStateObservedAt > 2000) pendingSince = observedAt;
              if (command.external_link_parts > 0 && command.linked_pending_timeout_ms > 0 &&
                  Date.now() - pendingSince >= command.linked_pending_timeout_ms) {
                const error = new Error(`Rebuild remained Pending for ${command.linked_pending_timeout_ms / 1000} seconds with ${command.external_link_parts} external-link parts; workbook left unverified`);
                error.code = 'RebuildPendingExternalLinks';
                throw error;
              }
            } else {
              pendingSince = null;
            }
            lastStateObservedAt = observedAt;
            if (Date.now() >= deadline) throw new Error('Targeted rebuild did not finish');
            await new Promise(resolve => setTimeout(resolve, 25));
          }
          rebuildEvidence = {
            state_from_dispatch: String(stateFromDispatch),
            done_observed_in_dispatch_batch: completedInDispatchBatch,
            completion_basis: completedInDispatchBatch ? 'done_in_calculate_batch' : 'done_after_poll'
          };
        }
        reportProgress('saving_workbook');
        context.workbook.save(Excel.SaveBehavior.save);
        await context.sync();
        reportProgress('workbook_saved');
        return {saved: true, ...(rebuildEvidence ? {rebuild_completion: rebuildEvidence} : {})};
      }
      if (command.kind === 'reference_objects') {
        const sheet = context.workbook.worksheets.getItem(command.sheet);
        sheet.shapes.load('items/name,items/type,items/top,items/left,items/width,items/height,items/rotation');
        sheet.charts.load('items/name,items/top,items/left,items/width,items/height');
        await context.sync();
        const geometry = item => ({top: item.top, left: item.left, width: item.width, height: item.height});
        return {objects: [
          ...sheet.shapes.items.map(shape => ({
            name: shape.name, kind: shape.type, rotation: shape.rotation, geometry: geometry(shape),
          })),
          ...sheet.charts.items.map(chart => ({
            name: chart.name, kind: 'Chart', rotation: 0, geometry: geometry(chart),
          })),
        ]};
      }
      if (command.kind === 'charts') {
        const sheets = context.workbook.worksheets;
        sheets.load('items/name');
        await context.sync();
        for (const sheet of sheets.items) sheet.charts.load('items/name,items/top,items/left,items/width,items/height');
        await context.sync();
        const charts = sheets.items.flatMap(sheet => sheet.charts.items.map((chart, index) => ({
          sheet: sheet.name,
          name: chart.name,
          index,
          geometry: {top: chart.top, left: chart.left, width: chart.width, height: chart.height},
        })));
        return {charts};
      }
      if (command.kind === 'capture_chart') {
        const charts = context.workbook.worksheets.getItem(command.sheet).charts;
        const indexed = command.chart_index !== undefined && command.chart_index !== null;
        if (indexed && (!Number.isInteger(command.chart_index) || command.chart_index < 0)) {
          throw new Error('Invalid chart collection index');
        }
        const chart = indexed ? charts.getItemAt(command.chart_index) : charts.getItem(command.chart);
        chart.load('name,top,left,width,height');
        await context.sync();
        if (indexed && chart.name !== command.chart) {
          throw new Error('Chart collection order changed since enumeration');
        }
        const geometry = {top: chart.top, left: chart.left, width: chart.width, height: chart.height};
        if (chart.width === 0 || chart.height === 0) {
          return {non_rendering: true, reason: 'zero-area-chart', geometry};
        }
        const image = chart.getImage();
        await context.sync();
        return {
          image_base64: image.value,
          geometry
        };
      }
      if (command.kind === 'capture' || command.kind === 'capture_many') {
        const result = await captureRanges(context, command);
        return command.kind === 'capture'
          ? {...result.images[0], gridlines: result.gridlines, timings_ms: result.timings_ms}
          : result;
      }
      const range = context.workbook.worksheets.getItem(command.sheet).getRange(command.range);
      if (command.kind === 'measure') {
        range.load('top,left,width,height');
        await context.sync();
        return {top: range.top, left: range.left, width: range.width, height: range.height};
      }
      throw new Error(`Unknown targeted operation: ${command.kind}`);
    });
  }

  root.TargetedDiagnosis = {run};
}(typeof window !== 'undefined' ? window : globalThis));
