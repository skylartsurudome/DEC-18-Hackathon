import { Archivo, Instrument_Serif } from "next/font/google";

// Nostalgia's editorial type: a heavy, slightly condensed grotesque for headlines and a serif italic for quotes.
export const displayFont = Archivo({ subsets: ["latin"], axes: ["wdth"], variable: "--nst-display" });
export const quoteFont = Instrument_Serif({ subsets: ["latin"], weight: "400", style: ["normal", "italic"], variable: "--nst-quote" });
