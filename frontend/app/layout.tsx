import "./globals.css";
import type { Metadata } from "next";
export const metadata:Metadata={title:"FraudShield AI | Risk Operations",description:"Fraud detection SaaS starter with synthetic transaction monitoring"};
export default function RootLayout({children}:{children:React.ReactNode}) {return <html lang="en"><body>{children}</body></html>}
