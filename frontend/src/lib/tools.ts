import {
  Combine,
  FileText,
  Gauge,
  ImagePlus,
  Images,
  Lock,
  Scissors,
  type LucideIcon,
} from "lucide-react";

export type FieldType = "text" | "password" | "number" | "select" | "checkbox";

export interface SelectOption {
  value: string;
  label: string;
}

export interface ToolField {
  name: string;
  label: string;
  type: FieldType;
  placeholder?: string;
  defaultValue?: string | number | boolean;
  options?: SelectOption[];
  required?: boolean;
  help?: string;
  min?: number;
  max?: number;
  step?: number;
}

export interface Tool {
  slug: string;
  title: string;
  description: string;
  endpoint: string;
  fileField: "file" | "files";
  multiple: boolean;
  accept?: string;
  fields: ToolField[];
}

const PDF_ACCEPT = ".pdf,application/pdf";
const IMAGE_ACCEPT = ".png,.jpg,.jpeg,.bmp,.tif,.tiff,.gif,.webp,image/*";
const OFFICE_ACCEPT =
  ".doc,.docx,.odt,.rtf,.xls,.xlsx,.ods,.csv,.ppt,.pptx,.odp";

export const TOOLS: Tool[] = [
  {
    slug: "merge",
    title: "Merge PDFs",
    description: "Combine several PDF files into a single document.",
    endpoint: "merge",
    fileField: "files",
    multiple: true,
    accept: PDF_ACCEPT,
    fields: [
      { name: "output_name", label: "Output file name", type: "text", placeholder: "merged.pdf" },
      { name: "password", label: "Password (if inputs are protected)", type: "password" },
    ],
  },
  {
    slug: "split",
    title: "Split PDF",
    description: "Split a PDF into one file per page, delivered as a ZIP.",
    endpoint: "split",
    fileField: "file",
    multiple: false,
    accept: PDF_ACCEPT,
    fields: [
      {
        name: "name_template",
        label: "Page file name template",
        type: "text",
        defaultValue: "{stem}_p{page:0{width}d}.pdf",
        help: "Placeholders: {stem} {page} {total} {width}",
      },
      { name: "password", label: "Password (optional)", type: "password" },
    ],
  },
  {
    slug: "render-pages-to-images",
    title: "Pages to Images",
    description: "Render each PDF page to an image (PNG/JPG), delivered as a ZIP.",
    endpoint: "render-pages-to-images",
    fileField: "file",
    multiple: false,
    accept: PDF_ACCEPT,
    fields: [
      {
        name: "format",
        label: "Image format",
        type: "select",
        defaultValue: "png",
        options: [
          { value: "png", label: "PNG" },
          { value: "jpg", label: "JPG" },
        ],
      },
      { name: "dpi", label: "DPI", type: "number", defaultValue: 200, min: 1, max: 600, step: 1 },
      { name: "password", label: "Password (optional)", type: "password" },
    ],
  },
  {
    slug: "convert-images-to-pdf",
    title: "Images to PDF",
    description: "Combine one or more images into a single PDF.",
    endpoint: "convert-images-to-pdf",
    fileField: "files",
    multiple: true,
    accept: IMAGE_ACCEPT,
    fields: [
      { name: "output_name", label: "Output file name", type: "text", placeholder: "images.pdf" },
    ],
  },
  {
    slug: "convert-office-to-pdf",
    title: "Office to PDF",
    description: "Convert Word, Excel, or PowerPoint documents to PDF.",
    endpoint: "convert-office-to-pdf",
    fileField: "file",
    multiple: false,
    accept: OFFICE_ACCEPT,
    fields: [
      {
        name: "kind",
        label: "Document type",
        type: "select",
        defaultValue: "auto",
        options: [
          { value: "auto", label: "Auto-detect" },
          { value: "word", label: "Word" },
          { value: "excel", label: "Excel" },
          { value: "powerpoint", label: "PowerPoint" },
        ],
      },
      {
        name: "engine",
        label: "Engine",
        type: "select",
        defaultValue: "libreoffice",
        options: [
          { value: "libreoffice", label: "LibreOffice" },
          { value: "msoffice", label: "MS Office (Windows worker only)" },
        ],
      },
      { name: "output_name", label: "Output file name", type: "text", placeholder: "output.pdf" },
    ],
  },
  {
    slug: "set-password",
    title: "Protect PDF",
    description: "Encrypt a PDF with a password.",
    endpoint: "set-password",
    fileField: "file",
    multiple: false,
    accept: PDF_ACCEPT,
    fields: [
      { name: "user_pass", label: "New password", type: "password", required: true },
      { name: "open_password", label: "Current password (if already protected)", type: "password" },
      { name: "output_name", label: "Output file name", type: "text", placeholder: "encrypted.pdf" },
    ],
  },
  {
    slug: "optimize",
    title: "Optimize PDF",
    description: "Reduce PDF file size with several strategies.",
    endpoint: "optimize",
    fileField: "file",
    multiple: false,
    accept: PDF_ACCEPT,
    fields: [
      {
        name: "method",
        label: "Method",
        type: "select",
        defaultValue: "pikepdf",
        options: [
          { value: "pikepdf", label: "pikepdf (lossless)" },
          { value: "gs", label: "Ghostscript" },
          { value: "raster", label: "Rasterize" },
        ],
      },
      {
        name: "gs_preset",
        label: "Ghostscript preset",
        type: "select",
        defaultValue: "ebook",
        options: [
          { value: "screen", label: "screen" },
          { value: "ebook", label: "ebook" },
          { value: "printer", label: "printer" },
          { value: "prepress", label: "prepress" },
        ],
      },
      { name: "raster_dpi", label: "Raster DPI", type: "number", defaultValue: 150, min: 1, max: 600, step: 1 },
      { name: "raster_jpeg_quality", label: "Raster JPEG quality", type: "number", defaultValue: 75, min: 1, max: 100, step: 1 },
      { name: "linearize", label: "Linearize (web-optimized)", type: "checkbox" },
      { name: "raster_grayscale", label: "Rasterize in grayscale", type: "checkbox" },
      { name: "open_password", label: "Password (optional)", type: "password" },
      { name: "output_name", label: "Output file name", type: "text", placeholder: "optimized.pdf" },
    ],
  },
];

export function getTool(slug: string): Tool | undefined {
  return TOOLS.find((t) => t.slug === slug);
}

export const TOOL_ICONS: Record<string, LucideIcon> = {
  merge: Combine,
  split: Scissors,
  "render-pages-to-images": Images,
  "convert-images-to-pdf": ImagePlus,
  "convert-office-to-pdf": FileText,
  "set-password": Lock,
  optimize: Gauge,
};
