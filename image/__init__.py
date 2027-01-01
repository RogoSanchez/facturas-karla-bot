"""Módulo de procesamiento de imágenes."""
from .processor import ImageProcessor, CroppedInvoice, crop_invoice_region

__all__ = ["ImageProcessor", "CroppedInvoice", "crop_invoice_region"]