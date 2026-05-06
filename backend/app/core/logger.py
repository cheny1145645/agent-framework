"""
OmniAgent 强日志系统 - 用于调试前后端交互
日志文件位置: backend/logs/
"""
import json
import logging
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional

# 日志目录
LOGS_DIR = Path(__file__).parent.parent.parent / "logs"
LOGS_DIR.mkdir(exist_ok=True)

# 主日志文件
LOG_FILE = LOGS_DIR / f"omniagent_{datetime.now().strftime('%Y%m%d')}.log"
API_LOG_FILE = LOGS_DIR / f"api_{datetime.now().strftime('%Y%m%d')}.log"
LLM_LOG_FILE = LOGS_DIR / f"llm_{datetime.now().strftime('%Y%m%d')}.log"
AGENT_LOG_FILE = LOGS_DIR / f"agent_{datetime.now().strftime('%Y%m%d')}.log"

# 配置日志格式
formatter = logging.Formatter(
    '[%(asctime)s] [%(levelname)s] %(message)s',
    datefmt='%H:%M:%S'
)

# 创建文件处理器
file_handler = logging.FileHandler(LOG_FILE, encoding='utf-8')
file_handler.setFormatter(formatter)

# 创建控制台处理器
console_handler = logging.StreamHandler()
console_handler.setFormatter(formatter)

# 主日志器
logger = logging.getLogger("omniagent")
logger.setLevel(logging.DEBUG)
logger.addHandler(file_handler)
logger.addHandler(console_handler)

# API 专用日志器
api_logger = logging.getLogger("omniagent.api")
api_handler = logging.FileHandler(API_LOG_FILE, encoding='utf-8')
api_handler.setFormatter(formatter)
api_logger.addHandler(api_handler)

# LLM 专用日志器
llm_logger = logging.getLogger("omniagent.llm")
llm_handler = logging.FileHandler(LLM_LOG_FILE, encoding='utf-8')
llm_handler.setFormatter(formatter)
llm_logger.addHandler(llm_handler)

# Agent 专用日志器
agent_logger = logging.getLogger("omniagent.agent")
agent_handler = logging.FileHandler(AGENT_LOG_FILE, encoding='utf-8')
agent_handler.setFormatter(formatter)
agent_logger.addHandler(agent_handler)


def log_api_request(method: str, path: str, body: Optional[Dict] = None, client_ip: str = ""):
    """记录 API 请求"""
    api_logger.info(f"📥 API请求 | {method} {path}")
    if body:
        # 截断过长的内容
        body_str = json.dumps(body, ensure_ascii=False)
        if len(body_str) > 1000:
            body_str = body_str[:1000] + "... [截断]"
        api_logger.debug(f"   请求体: {body_str}")


def log_api_response(path: str, status: int, response_data: Any, duration_ms: float):
    """记录 API 响应"""
    status_icon = "✅" if 200 <= status < 300 else "❌"
    api_logger.info(f"📤 API响应 | {status_icon} {path} | 状态:{status} | 耗时:{duration_ms:.1f}ms")
    if response_data and not isinstance(response_data, (bytes, str)):
        resp_str = json.dumps(response_data, ensure_ascii=False) if isinstance(response_data, dict) else str(response_data)
        if len(resp_str) > 800:
            resp_str = resp_str[:800] + "... [截断]"
        api_logger.debug(f"   响应体: {resp_str}")


def log_sse_event(event_type: str, data: Any, conversation_id: Optional[str] = None):
    """记录 SSE 事件"""
    conv_id = f"[{conversation_id}]" if conversation_id else ""
    data_str = str(data)[:500]  # 截断
    agent_logger.info(f"📡 SSE事件 | {conv_id} 类型:{event_type} | 数据:{data_str}")


def log_llm_request(model: str, messages: list, temperature: float = 0.7):
    """记录 LLM 请求"""
    llm_logger.info(f"🤖 LLM请求 | 模型:{model} | 温度:{temperature}")
    llm_logger.debug(f"   消息数:{len(messages)}")
    for i, msg in enumerate(messages[-3:]):  # 只显示最后3条
        role = msg.get('role', 'unknown')
        content = msg.get('content', '')
        if isinstance(content, str):
            content = content[:200] + "..." if len(content) > 200 else content
        llm_logger.debug(f"   [{role}]: {content}")


def log_llm_response(model: str, response_text: str, usage: Optional[Dict] = None, duration_ms: float = 0):
    """记录 LLM 响应"""
    usage_str = ""
    if usage:
        prompt_tokens = usage.get('prompt_tokens', 0)
        completion_tokens = usage.get('completion_tokens', 0)
        usage_str = f" | Tokens:{prompt_tokens}/{completion_tokens}"
    
    response_preview = response_text[:300] + "..." if len(response_text) > 300 else response_text
    llm_logger.info(f"📝 LLM响应 | 模型:{model} | 耗时:{duration_ms:.1f}ms{usage_str}")
    llm_logger.debug(f"   内容:{response_preview}")


def log_llm_stream_chunk(chunk: str, is_first: bool = False, is_last: bool = False):
    """记录 LLM 流式响应块"""
    if is_first:
        llm_logger.debug(f"   流式开始...")
    elif is_last:
        llm_logger.debug(f"   流式结束")
    # 中间块不记录，避免日志过大


def log_tool_call(tool_name: str, params: Dict, conversation_id: Optional[str] = None):
    """记录工具调用"""
    conv_id = f"[{conversation_id}]" if conversation_id else ""
    params_str = json.dumps(params, ensure_ascii=False)[:400]
    agent_logger.info(f"🔧 工具调用 | {conv_id} {tool_name} | 参数:{params_str}")


def log_tool_result(tool_name: str, result: Any, success: bool = True, duration_ms: float = 0):
    """记录工具执行结果"""
    icon = "✅" if success else "❌"
    result_str = str(result)[:400] if result else "None"
    agent_logger.info(f"📊 工具结果 | {icon} {tool_name} | 耗时:{duration_ms:.1f}ms | 结果:{result_str}")


def log_agent_start(conversation_id: str, user_message: str, tools_enabled: list = None):
    """记录 Agent 开始处理"""
    tools_str = f" | 工具:{tools_enabled}" if tools_enabled else ""
    agent_logger.info(f"🚀 Agent启动 | [{conversation_id}] | 消息:{user_message[:100]}...{tools_str}")


def log_agent_end(conversation_id: str, final_response: str, tool_calls_count: int = 0):
    """记录 Agent 结束处理"""
    agent_logger.info(f"🏁 Agent结束 | [{conversation_id}] | 工具调用次数:{tool_calls_count}")
    agent_logger.debug(f"   最终回复:{final_response[:200]}...")


def log_error(context: str, error: Exception, extra: Dict = None):
    """记录错误"""
    error_msg = str(error)
    logger.error(f"💥 错误 | {context} | {type(error).__name__}: {error_msg}")
    if extra:
        logger.debug(f"   额外信息: {json.dumps(extra, ensure_ascii=False)}")


def log_database_operation(operation: str, table: str, record_id: Optional[str] = None, success: bool = True):
    """记录数据库操作"""
    icon = "✅" if success else "❌"
    record_info = f" | ID:{record_id}" if record_id else ""
    logger.debug(f"🗄️ 数据库 | {icon} {operation} {table}{record_info}")


# 快捷函数
def debug(msg: str):
    logger.debug(msg)

def info(msg: str):
    logger.info(msg)

def warning(msg: str):
    logger.warning(msg)

def error(msg: str):
    logger.error(msg)
