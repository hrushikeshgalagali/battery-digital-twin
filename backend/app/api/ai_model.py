"""AI Model API Routes"""

from fastapi import APIRouter, Request

router = APIRouter()


@router.get("/status")
async def model_status(request: Request):
    loader = request.app.state.model_loader
    return loader.status_dict()


@router.post("/reload")
async def reload_model(request: Request):
    loader = request.app.state.model_loader
    loader.try_load()
    from app.simulation.experiment_runner import get_runner
    get_runner().set_ai_engine(loader)
    return loader.status_dict()
