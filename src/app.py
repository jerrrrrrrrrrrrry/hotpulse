"""HotPulse Web 应用"""
import asyncio
import json
import logging
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

from src.analyzer import Analyzer
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from src.config import load_config, AppConfig
from src.commentator import Commentator
from src.digest import DigestGenerator
from src.engine import Engine
from src.llm_client import LLMClient
from src.relationship_manager import RelationshipManager
from src.reporter import Reporter
from src.scheduler import setup_scheduler

logger = logging.getLogger(__name__)

# 全局状态
_engine: Engine | None = None
_reporter: Reporter | None = None
_commentator: Commentator | None = None
_llm_client: LLMClient | None = None
_config: AppConfig | None = None
_analyzer: Analyzer | None = None
_digest: DigestGenerator | None = None
_relationship_mgr: RelationshipManager | None = None
_fetch_lock = asyncio.Lock()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    global _engine, _reporter, _commentator, _llm_client, _config, _analyzer, _digest, _relationship_mgr

    # 启动
    cfg = load_config("config.yaml")
    _config = cfg
    _reporter = Reporter(cfg.report)
    _llm_client = LLMClient(cfg.ai)
    _relationship_mgr = RelationshipManager(_llm_client, cfg.ai)
    _analyzer = Analyzer(_llm_client, cfg.ai, _relationship_mgr)
    _digest = DigestGenerator(_llm_client, cfg.ai)
    _commentator = Commentator(cfg.ai, _llm_client)
    _engine = Engine(
        cfg,
        commentator=_commentator,
        analyzer=_analyzer,
        relationship_manager=_relationship_mgr,
    )

    scheduler = setup_scheduler(_engine, cfg)
    if cfg.schedule.interval_minutes > 0:
        scheduler.start()
        logger.info("调度器已启动")

    yield

    # 关闭
    if getattr(scheduler, "running", False):
        scheduler.shutdown(wait=False)
        logger.info("调度器已关闭")


def create_app() -> FastAPI:
    """创建 FastAPI 应用实例"""
    app = FastAPI(title="HotPulse", lifespan=lifespan)

    # 静态文件
    static_dir = Path(__file__).parent.parent / "static"
    static_dir.mkdir(exist_ok=True)
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

    # 模板
    templates_dir = Path(__file__).parent / "templates"
    templates = Jinja2Templates(directory=str(templates_dir))

    @app.get("/", response_class=HTMLResponse)
    async def index(request: Request):
        """首页 — 展示最新报告"""
        reporter = _reporter
        reports = reporter.list_reports() if reporter else []
        report = None
        json_path = ""
        if reports:
            try:
                json_path = reports[0]["json_path"]
                report = reporter.load_report(json_path) if reporter else None
            except Exception as e:
                logger.error(f"加载报告失败: {e}")

        return templates.TemplateResponse("index.html", {
            "request": request,
            "report": report,
            "reports": reports,
            "json_path": json_path.replace("\\", "/"),
        })

    @app.get("/history", response_class=HTMLResponse)
    async def history(request: Request):
        """历史报告列表"""
        reports = _reporter.list_reports() if _reporter else []
        return templates.TemplateResponse("history.html", {
            "request": request,
            "reports": reports,
        })

    @app.get("/history/{date}/{time}", response_class=HTMLResponse)
    async def view_report(request: Request, date: str, time: str):
        """查看指定报告"""
        if not _reporter:
            return RedirectResponse("/")
        json_path = str(Path(_reporter.config.output_dir) / date / f"{time}.json")
        try:
            report = _reporter.load_report(json_path)
        except FileNotFoundError:
            return RedirectResponse("/history")
        return templates.TemplateResponse("index.html", {
            "request": request,
            "report": report,
            "reports": _reporter.list_reports(),
            "viewing_date": date,
            "viewing_time": time,
            "json_path": json_path.replace("\\", "/"),
        })

    @app.post("/fetch")
    async def manual_fetch():
        """手动触发抓取"""
        if not _engine:
            return RedirectResponse("/", status_code=303)
        async with _fetch_lock:
            await _engine.run()
        return RedirectResponse("/", status_code=303)

    @app.get("/api/status")
    async def api_status():
        """API: 系统状态"""
        reports = _reporter.list_reports() if _reporter else []
        return {
            "last_fetch": reports[0]["date"] + " " + reports[0]["time"].replace("-", ":") if reports else None,
            "total_reports": len(reports),
            "interval_minutes": _config.schedule.interval_minutes if _config else 0,
        }

    @app.get("/api/models")
    async def api_models():
        if not _commentator:
            return JSONResponse({"models": []})
        return JSONResponse({"models": _commentator.get_available_models()})

    @app.post("/api/translate")
    async def translate_item(request: Request):
        """翻译单条热点信息，结果持久化到 JSON 文件。"""
        if not _commentator or not _reporter:
            return JSONResponse({"error": "服务未就绪"}, status_code=503)

        body = await request.json()
        source = body.get("source", "")
        item_index = body.get("index", -1)
        json_path = body.get("json_path", "").replace("\\", "/")
        model_id = body.get("model_id", "")

        if not json_path or item_index < 0:
            return JSONResponse({"error": "参数缺失"}, status_code=400)

        # 加载报告
        try:
            report = _reporter.load_report(json_path)
        except FileNotFoundError:
            return JSONResponse({"error": "报告不存在"}, status_code=404)

        # 找到对应的 item
        target_item = None
        for result in report.results:
            if result.source == source:
                if 0 <= item_index < len(result.items):
                    target_item = result.items[item_index]
                break

        if not target_item:
            return JSONResponse({"error": "未找到对应条目"}, status_code=404)

        mid = model_id or (_config.ai.default_model if _config else "")

        # 已翻译过，直接返回
        if mid and mid in target_item.translations:
            translated = target_item.translations.get(mid, {})
            return JSONResponse(
                {
                    "model_id": mid,
                    "title_zh": translated.get("title_zh", ""),
                    "summary_zh": translated.get("summary_zh", ""),
                }
            )
        if mid == (_config.ai.default_model if _config else "") and target_item.title_zh:
            return JSONResponse(
                {
                    "model_id": mid,
                    "title_zh": target_item.title_zh,
                    "summary_zh": target_item.summary_zh,
                }
            )

        # 调用 LLM 翻译
        await _commentator.translate_item(target_item, model_id=model_id)

        translated = target_item.translations.get(mid, {}) if mid else {}
        title_zh = translated.get("title_zh", target_item.title_zh)
        summary_zh = translated.get("summary_zh", target_item.summary_zh)

        if not title_zh:
            return JSONResponse({"error": "翻译失败，请检查模型配置或网络环境"}, status_code=500)

        # 持久化到 JSON 文件
        try:
            json_file = Path(json_path)
            with open(json_file, "w", encoding="utf-8") as f:
                json.dump(report.to_dict(), f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.warning(f"翻译结果持久化失败: {e}")

        return JSONResponse({
            "model_id": mid,
            "title_zh": title_zh,
            "summary_zh": summary_zh,
            "release_notes_zh": translated.get("release_notes_zh", ""),
        })

    @app.post("/api/comment")
    async def comment_item(request: Request):
        """对单条热点信息生成指定模型点评，结果持久化到 JSON 文件。"""
        if not _commentator or not _reporter:
            return JSONResponse({"error": "服务未就绪"}, status_code=503)

        body = await request.json()
        source = body.get("source", "")
        item_index = body.get("index", -1)
        json_path = body.get("json_path", "").replace("\\", "/")
        model_id = body.get("model_id", "")

        if not json_path or item_index < 0:
            return JSONResponse({"error": "参数缺失"}, status_code=400)

        try:
            report = _reporter.load_report(json_path)
        except FileNotFoundError:
            return JSONResponse({"error": "报告不存在"}, status_code=404)

        target_item = None
        for result in report.results:
            if result.source == source:
                if 0 <= item_index < len(result.items):
                    target_item = result.items[item_index]
                break

        if not target_item:
            return JSONResponse({"error": "未找到对应条目"}, status_code=404)

        mid = model_id or (_config.ai.default_model if _config else "")

        if mid and mid in target_item.ai_comments:
            return JSONResponse({"model_id": mid, "comment": target_item.ai_comments.get(mid, "")})
        if mid == (_config.ai.default_model if _config else "") and target_item.ai_comment:
            return JSONResponse({"model_id": mid, "comment": target_item.ai_comment})

        await _commentator.comment_items([target_item], model_id=model_id)

        try:
            json_file = Path(json_path)
            with open(json_file, "w", encoding="utf-8") as f:
                json.dump(report.to_dict(), f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.warning(f"评论结果持久化失败: {e}")

        return JSONResponse({"model_id": mid, "comment": target_item.ai_comments.get(mid, "")})

    @app.post("/api/fetch-summary")
    async def api_fetch_summary(request: Request):
        if not _digest or not _reporter:
            return JSONResponse({"error": "服务未就绪"}, status_code=503)
        body = await request.json()
        json_path = body.get("json_path", "").replace("\\", "/")
        model_id = body.get("model_id", "") or (_config.ai.default_model if _config else "")
        if not json_path:
            return JSONResponse({"error": "参数缺失"}, status_code=400)
        try:
            report = _reporter.load_report(json_path)
        except FileNotFoundError:
            return JSONResponse({"error": "报告不存在"}, status_code=404)

        try:
            summary = await _digest.generate_fetch_summary(report, model_id)
        except Exception as e:
            logger.warning(f"生成概述失败: {e}")
            return JSONResponse({"error": "生成概述失败，请检查模型配置或网络环境"}, status_code=500)
        report.fetch_summary = summary
        report.fetch_summary_model = model_id
        report.fetch_summary_ts = datetime.now(timezone.utc).isoformat()

        try:
            json_file = Path(json_path)
            with open(json_file, "w", encoding="utf-8") as f:
                json.dump(report.to_dict(), f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.warning(f"摘要持久化失败: {e}")

        return JSONResponse({"summary": summary, "model_id": model_id, "timestamp": report.fetch_summary_ts})

    @app.post("/api/deep-dive")
    async def api_deep_dive(request: Request):
        if not _analyzer or not _reporter:
            return JSONResponse({"error": "服务未就绪"}, status_code=503)
        body = await request.json()
        source = body.get("source", "")
        item_index = body.get("index", -1)
        json_path = body.get("json_path", "").replace("\\", "/")
        model_id = body.get("model_id", "") or (_config.ai.default_model if _config else "")
        if not json_path or item_index < 0:
            return JSONResponse({"error": "参数缺失"}, status_code=400)
        try:
            report = _reporter.load_report(json_path)
        except FileNotFoundError:
            return JSONResponse({"error": "报告不存在"}, status_code=404)

        target_item = None
        for result in report.results:
            if result.source == source:
                if 0 <= item_index < len(result.items):
                    target_item = result.items[item_index]
                break
        if not target_item:
            return JSONResponse({"error": "未找到对应条目"}, status_code=404)

        if model_id in target_item.deep_dives:
            return JSONResponse({"analysis": target_item.deep_dives[model_id], "model_id": model_id, "cached": True})

        try:
            analysis = await _analyzer.deep_dive(target_item, model_id)
        except Exception as e:
            logger.warning(f"深度解读失败: {e}")
            return JSONResponse({"error": "深度解读失败，请检查模型配置或网络环境"}, status_code=500)
        target_item.deep_dives[model_id] = analysis

        try:
            with open(Path(json_path), "w", encoding="utf-8") as f:
                json.dump(report.to_dict(), f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.warning(f"深度解读持久化失败: {e}")

        return JSONResponse({"analysis": analysis, "model_id": model_id, "cached": False})

    @app.post("/api/analyze")
    async def api_analyze(request: Request):
        if not _analyzer or not _reporter:
            return JSONResponse({"error": "服务未就绪"}, status_code=503)
        body = await request.json()
        items_spec = body.get("items", [])
        json_path = body.get("json_path", "").replace("\\", "/")
        model_id = body.get("model_id", "") or (_config.ai.default_model if _config else "")
        if not json_path or not items_spec:
            return JSONResponse({"error": "参数缺失"}, status_code=400)
        try:
            report = _reporter.load_report(json_path)
        except FileNotFoundError:
            return JSONResponse({"error": "报告不存在"}, status_code=404)

        selected_items = []
        for spec in items_spec:
            src = spec.get("source", "")
            idx = spec.get("index", -1)
            for result in report.results:
                if result.source == src and 0 <= idx < len(result.items):
                    selected_items.append(result.items[idx])
                    break

        if not selected_items:
            return JSONResponse({"error": "未找到选中条目"}, status_code=404)

        try:
            analysis = await _analyzer.analyze_items(selected_items, model_id)
        except Exception as e:
            logger.warning(f"专家分析失败: {e}")
            return JSONResponse({"error": "专家分析失败，请检查模型配置或网络环境"}, status_code=500)

        report.analyses.append({
            "items": [{"source": s.get("source"), "index": s.get("index")} for s in items_spec],
            "model_id": model_id,
            "content": analysis,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })
        try:
            with open(Path(json_path), "w", encoding="utf-8") as f:
                json.dump(report.to_dict(), f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.warning(f"分析结果持久化失败: {e}")

        return JSONResponse({"analysis": analysis, "model_id": model_id})

    @app.get("/api/weekly-digest")
    async def api_weekly_digest(request: Request):
        if not _digest or not _reporter:
            return JSONResponse({"error": "服务未就绪"}, status_code=503)
        model_id = request.query_params.get("model_id", "") or (_config.ai.default_model if _config else "")

        all_reports_meta = _reporter.list_reports()
        cutoff = datetime.now(timezone.utc) - timedelta(days=7)

        recent_reports = []
        source_paths = []
        for meta in all_reports_meta:
            try:
                report = _reporter.load_report(meta["json_path"])
                if report.timestamp:
                    ts = datetime.fromisoformat(report.timestamp.replace("Z", "+00:00"))
                    if ts >= cutoff:
                        recent_reports.append(report)
                        source_paths.append(meta["json_path"])
            except Exception:
                continue

        if not recent_reports:
            return JSONResponse({"error": "过去7天内没有抓取报告，无法生成周报"}, status_code=404)

        try:
            digest = await _digest.generate_weekly_digest(recent_reports, model_id)
        except Exception as e:
            logger.warning(f"生成周报失败: {e}")
            return JSONResponse({"error": "生成周报失败，请检查模型配置或网络环境"}, status_code=500)

        now = datetime.now(timezone.utc)
        week_str = now.strftime("%Y-W%V")
        weekly_dir = Path(_reporter.config.output_dir) / "weekly"
        weekly_dir.mkdir(parents=True, exist_ok=True)
        weekly_path = weekly_dir / f"{week_str}.json"

        weekly_data = {
            "content": digest,
            "model_id": model_id,
            "generated_at": now.isoformat(),
            "source_reports": source_paths,
        }

        try:
            with open(weekly_path, "w", encoding="utf-8") as f:
                json.dump(weekly_data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.warning(f"周报保存失败: {e}")

        return JSONResponse({"content": digest, "model_id": model_id, "week": week_str})

    @app.get("/api/relationships")
    async def api_get_relationships():
        if not _relationship_mgr:
            return JSONResponse({"error": "服务未就绪"}, status_code=503)
        return JSONResponse(_relationship_mgr.load())

    @app.put("/api/relationships")
    async def api_put_relationships(request: Request):
        if not _relationship_mgr:
            return JSONResponse({"error": "服务未就绪"}, status_code=503)
        body = await request.json()
        _relationship_mgr.save(body, updated_by="user")
        return JSONResponse({"ok": True})

    @app.get("/weekly", response_class=HTMLResponse)
    async def weekly_page(request: Request):
        weekly_dir = Path(_reporter.config.output_dir) / "weekly" if _reporter else Path("reports/weekly")
        digests = []
        if weekly_dir.exists():
            for f in sorted(weekly_dir.glob("*.json"), reverse=True):
                try:
                    data = json.loads(f.read_text(encoding="utf-8"))
                    digests.append({"week": f.stem, "data": data})
                except Exception:
                    continue
        return templates.TemplateResponse("weekly.html", {"request": request, "digests": digests})

    @app.get("/relationships", response_class=HTMLResponse)
    async def relationships_page(request: Request):
        graph = _relationship_mgr.load() if _relationship_mgr else {}
        return templates.TemplateResponse("relationships.html", {"request": request, "graph": graph})

    return app
