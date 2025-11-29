from opentelemetry import trace
from opentelemetry.exporter.cloud_trace import CloudTraceSpanExporter
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from app.core.config import settings

def setup_telemetry(app):
    """
    Enables Google Cloud Trace for the FastAPI application.
    """
    if settings.MOCK_MODE:
        return # Skip in local dev to avoid auth errors

    # 1. Set Provider
    tracer_provider = TracerProvider()
    trace.set_tracer_provider(tracer_provider)

    # 2. Configure Exporter (Sends traces to Google Cloud)
    cloud_trace_exporter = CloudTraceSpanExporter()
    
    # 3. Batch Processor (Don't block the request, send traces in background)
    span_processor = BatchSpanProcessor(cloud_trace_exporter)
    tracer_provider.add_span_processor(span_processor)

    # 4. Instrument FastAPI automatically
    FastAPIInstrumentor.instrument_app(app)
    
    return tracer_provider