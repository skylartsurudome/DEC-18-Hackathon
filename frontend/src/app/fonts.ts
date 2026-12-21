import { Archivo } from "next/font/google";

// One family for the product: Archivo's width axis does both jobs, expanded and heavy for display, normal for text.
export const archivo = Archivo({ subsets: ["latin"], axes: ["wdth"], variable: "--font-archivo", display: "swap" });
