# Stage 1: Build dependencies
FROM python:3.10-slim AS builder

WORKDIR /app

# 安装必要的系统依赖（例如编译 C++ 依赖库所需的 build-essential）
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# 复制依赖声明文件并编译/安装依赖到 --user 目录下
COPY requirements.txt .
RUN pip install --user --no-cache-dir -r requirements.txt

# Stage 2: Final runtime image
FROM python:3.10-slim AS runner

WORKDIR /app

# 仅从 builder 阶段复制已经编译安装好的 Python 依赖库，极大地减少镜像体积
COPY --from=builder /root/.local /root/.local

# 确保环境变量 PATH 中包含用户的二进制路径
ENV PATH=/root/.local/bin:$PATH

# 复制整个项目代码到工作区
COPY . .

# 暴露 FastAPI 运行端口
EXPOSE 8000

# 运行 FastAPI 服务
CMD ["python", "-m", "uvicorn", "src.api:app", "--host", "0.0.0.0", "--port", "8000"]

