// The paper copy (SCRUM-1008): the chart's capture is asked for at the moment of printing, and the
// print view exists only while the browser's print dialog is up (SCRUM-830).

import { useCallback, useEffect, useRef, useState } from "react";

import type { ChartBaseId } from "./chartSources";
import { chartPrintable } from "./chartSources";
import {
  type CaptureChart,
  type ChartPicture,
  type PrintChoice,
  printFileName,
} from "./printing";

export function usePrint({ chart, legName }: { chart: ChartBaseId; legName: string }) {
  const capture = useRef<CaptureChart | null>(null);
  // The page's title before a print, put back when the dialog closes (SCRUM-869).
  const titleBeforePrint = useRef<string | null>(null);
  const [picture, setPicture] = useState<ChartPicture | null>(null);
  const [printing, setPrinting] = useState(false);
  // Each press is its own print job (SCRUM-875). A browser whose print() blocks until the dialog
  // closes can fire `afterprint` inside that call; a second press that only set `printing` again
  // would change no state, so the effect would not run and nothing would print.
  const [printJob, setPrintJob] = useState(0);
  // Whether the print copy's chart image has finished decoding (SCRUM-877): the dialog is held
  // until it has, because a sheet taken before then carries no chart.
  const [pictureReady, setPictureReady] = useState(false);
  // What the sheet shows when a mark is off the chart's view (SCRUM-1098). It lives here, beside the
  // picture, so a crew that cancels the dialog and prints again keeps the choice it made.
  const [choice, setChoice] = useState<PrintChoice>("view");

  /**
   * Print the plan: take the chart's picture now, mount the print view, and let the browser's own
   * dialog do the rest. A chart licensed for display only is not captured, and the print says why.
   */
  const printPlan = () => {
    const shot = chartPrintable(chart).printable ? (capture.current?.() ?? null) : null;
    // A saved PDF takes the page's title as its name, so for as long as the dialog is up the title
    // is the course and the day (SCRUM-869).
    if (titleBeforePrint.current === null) {
      titleBeforePrint.current = document.title;
    }
    document.title = printFileName(legName);
    setPicture(shot);
    // No picture is nothing to wait for; the copy says why the chart is missing.
    setPictureReady(shot === null);
    setPrinting(true);
    setPrintJob((job) => job + 1);
  };
  const markPictureReady = useCallback(() => setPictureReady(true), []);

  // The view must be in the document before the dialog opens, so it is printed from the effect that
  // follows the render. `afterprint` is the browser saying the dialog has closed: the copy goes then.
  // The listener goes on before print(), because a browser whose print() blocks until the dialog
  // closes fires `afterprint` inside the call, and a listener added afterwards never sees it
  // (SCRUM-875).
  useEffect(() => {
    if (!printing || !pictureReady) {
      return;
    }
    const done = () => {
      setPrinting(false);
      setPrintJob(0);
      if (titleBeforePrint.current !== null) {
        document.title = titleBeforePrint.current;
        titleBeforePrint.current = null;
      }
    };
    window.addEventListener("afterprint", done);
    window.print();
    return () => window.removeEventListener("afterprint", done);
  }, [printing, pictureReady, printJob]);

  return { capture, picture, printing, printPlan, markPictureReady, choice, setChoice };
}
