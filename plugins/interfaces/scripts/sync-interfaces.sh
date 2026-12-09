#!/usr/bin/env bash
#
# Interfaces Skills 同步脚本
# 从 jakubkrehel/skills、emilkowalski/skills 与 Leonxlnx/taste-skill 三个上游
# 镜像到本地 interfaces/skills/，按主题并入而不是按 vendor 分目录
#
# Preserve the local router and every locally owned reference; mirror every upstream workflow by subject.

set -euo pipefail

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# 配置
UPSTREAM_REPO="https://github.com/jakubkrehel/skills.git"
UPSTREAM_BRANCH="main"
UPSTREAM_PATH="skills"
# 第二上游：Emil Kowalski 的设计工程流程
EMIL_UPSTREAM_REPO="https://github.com/emilkowalski/skills.git"
# 第三上游：design taste（Leonxlnx/taste-skill），单个 skill 目录
TASTE_UPSTREAM_REPO="https://github.com/Leonxlnx/taste-skill.git"
TASTE_UPSTREAM_BRANCH="main"
TASTE_UPSTREAM_PATH="skills/taste-skill"
# 本地路由器 skill（本地自有 SKILL.md，同步时保留；其余自有文件由 interfaces-sync.json 声明）
ROUTER="design-engineering"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" >/dev/null 2>&1 && pwd)"
TARGET_DIR="$SCRIPT_DIR/../skills"
BACKUP_DIR="$SCRIPT_DIR/../../../.backup/interfaces"
SYNC_JSON="$SCRIPT_DIR/../../../tools/skill-sync/interfaces-sync.json"
TRANSFORM="$SCRIPT_DIR/../../../tools/skill-sync/interfaces.py"
TEMP_DIR="$(mktemp -d "${TMPDIR:-/tmp}/dotcodex-interfaces-sync.XXXXXX")"

# 本地保留的顶层条目（不被覆盖）；SYNC.md 位于插件根，不在本树内
LOCAL_FILES=("$ROUTER")
# 本地自有路径，由 interfaces-sync.json 声明；main 启动时填充
OWNED_PATHS=()

log_info()    { printf "${BLUE}[INFO]${NC} %s\n" "$1"; }
log_success() { printf "${GREEN}[SUCCESS]${NC} %s\n" "$1"; }
log_warning() { printf "${YELLOW}[WARNING]${NC} %s\n" "$1"; }
log_error()   { printf "${RED}[ERROR]${NC} %s\n" "$1"; }

# 原地更新 SYNC.md 中 **Key**: value 形式的字段
update_sync_md_field() {
    local file="$1" key="$2" value="$3"
    if [[ "$OSTYPE" == "darwin"* ]]; then
        sed -i '' "s|^\*\*$key\*\*: .*|**$key**: $value|" "$file"
    else
        sed -i "s|^\*\*$key\*\*: .*|**$key**: $value|" "$file"
    fi
}

check_requirements() {
    local missing_tools=()
    for tool in git diff uv; do
        command -v "$tool" >/dev/null 2>&1 || missing_tools+=("$tool")
    done
    if [ ${#missing_tools[@]} -ne 0 ]; then
        log_error "缺少必要工具: ${missing_tools[*]}"
        exit 1
    fi
}

cleanup() {
    [ -d "$TEMP_DIR" ] && rm -rf "$TEMP_DIR"
}
trap cleanup EXIT

# 克隆上游 skills 目录（sparse checkout）
clone_upstream() {
    log_info "正在从上游仓库获取 skills 目录..."

    mkdir -p "$TEMP_DIR"
    git clone --depth 1 --filter=blob:none --sparse --branch "$UPSTREAM_BRANCH" \
        "$UPSTREAM_REPO" "$TEMP_DIR/repo" 2>/dev/null
    cd "$TEMP_DIR/repo"
    git sparse-checkout set --skip-checks "$UPSTREAM_PATH" 2>/dev/null
    cd - > /dev/null

    if [ ! -d "$TEMP_DIR/repo/$UPSTREAM_PATH" ]; then
        log_error "上游仓库中未找到 $UPSTREAM_PATH 目录"
        return 1
    fi

    git clone --depth 1 --filter=blob:none --sparse --branch main \
        "$EMIL_UPSTREAM_REPO" "$TEMP_DIR/emil" 2>/dev/null
    git -C "$TEMP_DIR/emil" sparse-checkout set --skip-checks skills 2>/dev/null

    git clone --depth 1 --filter=blob:none --sparse --branch "$TASTE_UPSTREAM_BRANCH" \
        "$TASTE_UPSTREAM_REPO" "$TEMP_DIR/taste" 2>/dev/null
    git -C "$TEMP_DIR/taste" sparse-checkout set --skip-checks "$TASTE_UPSTREAM_PATH" LICENSE 2>/dev/null
    if [ ! -f "$TEMP_DIR/taste/$TASTE_UPSTREAM_PATH/SKILL.md" ]; then
        log_error "上流仓库中未找到 $TASTE_UPSTREAM_PATH"
        return 1
    fi

    log_success "上游文件获取完成"
    return 0
}

# 本地自有路径（同步不覆盖、不删除，上游漂移由 --drift 报告）
owned_paths() {
    uv run --locked --project "$SCRIPT_DIR/../../.." python "$TRANSFORM" --owned
}

is_owned() {
    local relative="$1"
    local owned
    for owned in "${OWNED_PATHS[@]}"; do
        [ "$relative" = "$owned" ] && return 0
        case "$relative" in "$owned"/*) return 0 ;; esac
    done
    return 1
}

# 本地手工并入的文件：上游源文件变化时中止同步，要求人工再并入
check_curated_drift() {
    uv run --locked --project "$SCRIPT_DIR/../../.." python "$TRANSFORM" --drift \
        --jakub "$TEMP_DIR/repo/$UPSTREAM_PATH" \
        --emil "$TEMP_DIR/emil/skills" \
        --taste "$TEMP_DIR/taste/$TASTE_UPSTREAM_PATH"
}

record_curated_drift() {
    uv run --locked --project "$SCRIPT_DIR/../../.." python "$TRANSFORM" --drift --record \
        --jakub "$TEMP_DIR/repo/$UPSTREAM_PATH" \
        --emil "$TEMP_DIR/emil/skills" \
        --taste "$TEMP_DIR/taste/$TASTE_UPSTREAM_PATH" >/dev/null
    log_info "已记录本地自有文件的上游摘要"
}

# 创建备份
create_backup() {
    if [ ! -d "$TARGET_DIR" ]; then
        log_info "参考树不存在,跳过备份"
        return 0
    fi

    local timestamp
    timestamp=$(date +%Y%m%d_%H%M%S)
    mkdir -p "$BACKUP_DIR"
    local backup_path
    backup_path=$(mktemp -d "$BACKUP_DIR/$timestamp.XXXXXX")
    cp -R "$TARGET_DIR" "$backup_path/skills"
    log_success "已备份参考树到: $backup_path"
}

# Build a complete candidate before comparing or touching installed content.
check_diff() {
    local upstream_skills="$TEMP_DIR/repo/$UPSTREAM_PATH"
    local has_changes=false
    local new_count=0 changed_count=0 deleted_count=0

    log_info "检查文件差异..."

    local compare_dir="$TEMP_DIR/refpacked"
    uv run --locked --project "$SCRIPT_DIR/../../.." python "$TRANSFORM" "$upstream_skills" "$compare_dir" \
        --emil "$TEMP_DIR/emil/skills" --taste "$TEMP_DIR/taste/$TASTE_UPSTREAM_PATH" || return 2
    upstream_skills="$compare_dir"

    # 检查新增和变更的文件
    while IFS= read -r -d '' upstream_file; do
        local rel_path="${upstream_file#"$upstream_skills"/}"
        is_owned "$rel_path" && continue

        local local_file="$TARGET_DIR/$rel_path"

        if [ ! -f "$local_file" ]; then
            new_count=$((new_count + 1))
            has_changes=true
        elif ! diff -q "$local_file" "$upstream_file" >/dev/null 2>&1; then
            changed_count=$((changed_count + 1))
            has_changes=true
        fi
    done < <(find "$upstream_skills" -type f -print0)

    # 检查本地已删除的上游文件（本地自有文件与派生的 references/ 旧包除外）
    while IFS= read -r -d '' local_file; do
        local rel_path="${local_file#"$TARGET_DIR"/}"
        local basename
        basename=$(basename "$rel_path")

        local skip=false
        [[ "$rel_path" == .backup* ]] && skip=true
        is_owned "$rel_path" && skip=true
        for lf in "${LOCAL_FILES[@]}"; do
            [ "$basename" = "$lf" ] && [ "$(dirname "$rel_path")" = "." ] && skip=true && break
        done
        [ "$skip" = true ] && continue

        local upstream_file="$upstream_skills/$rel_path"
        if [ ! -f "$upstream_file" ]; then
            deleted_count=$((deleted_count + 1))
            has_changes=true
        fi
    done < <(find "$TARGET_DIR" -type f -print0)

    if [ "$has_changes" = true ]; then
        [ $new_count -gt 0 ]      && log_info "  新增: $new_count 个文件"
        [ $changed_count -gt 0 ] && log_info "  变更: $changed_count 个文件"
        [ $deleted_count -gt 0 ] && log_info "  删除: $deleted_count 个文件(上游已移除)"
        return 1
    else
        log_success "所有文件已是最新版本"
        return 0
    fi
}

# 执行同步
sync_files() {
    local no_backup="$1"

    if [ "$no_backup" != "true" ]; then
        create_backup
    fi

    log_info "正在同步文件..."

    # 删除旧的上游内容（保留本地路由器、同步文档与备份）
    while IFS= read -r -d '' item; do
        local basename
        basename=$(basename "$item")

        local skip=false
        for local_file in "${LOCAL_FILES[@]}"; do
            [ "$basename" = "$local_file" ] && skip=true && break
        done
        [ "$basename" = ".backup" ] && skip=true
        [ "$skip" = true ] && continue

        rm -rf "$item"
    done < <(find "$TARGET_DIR" -maxdepth 1 -mindepth 1 -print0)

    # Remove every generated file under the router. Locally owned files are kept
    # at any depth, including a hand-merged topic file whose upstream name matches.
    while IFS= read -r -d '' generated; do
        local relative="${generated#"$TARGET_DIR"/}"
        is_owned "$relative" && continue
        rm -f "$generated"
    done < <(find "$TARGET_DIR/$ROUTER" -type f -print0)
    # One rmdir per directory: a parent is tested for emptiness only after its
    # children are gone, which a single batched rmdir cannot do.
    find "$TARGET_DIR/$ROUTER" -depth -type d -empty -exec rmdir {} \;
    cp -R "$TEMP_DIR/refpacked/." "$TARGET_DIR/"

    # 更新 SYNC.md 元数据：同步日期 / 上游分支 / 同步到的 commit
    # （SYNC.md 位于插件根目录，不在 skills/ 树内）
    local sync_md="$SCRIPT_DIR/../SYNC.md"
    if [ -f "$sync_md" ]; then
        local synced_commit today
        today=$(date +%Y-%m-%d)
        synced_commit=$(git -C "$TEMP_DIR/repo" rev-parse --short HEAD 2>/dev/null || echo "unknown")
        update_sync_md_field "$sync_md" "Last sync" "$today"
        update_sync_md_field "$sync_md" "Synced commit" "$synced_commit"
        update_sync_md_field "$sync_md" "Emil synced commit" "$(git -C "$TEMP_DIR/emil" rev-parse HEAD)"
        update_sync_md_field "$sync_md" "Taste synced commit" "$(git -C "$TEMP_DIR/taste" rev-parse HEAD)"
        log_info "已更新 SYNC.md (date=$today, commit=$synced_commit)"
    fi
}

show_help() {
    cat << EOF
${BLUE}Interfaces Skills 同步脚本${NC}

${GREEN}用法:${NC}
    $0 [选项]

${GREEN}选项:${NC}
    -h, --help          显示此帮助信息
    -c, --check         仅检查是否有更新,不执行同步
    -f, --force         强制同步,跳过确认
    --no-backup         同步时不创建备份

${GREEN}示例:${NC}
    $0                  # 同步并备份现有文件
    $0 --check          # 仅检查更新
    $0 --force          # 强制同步,跳过确认

${GREEN}上游仓库:${NC}
    $UPSTREAM_REPO (branch: $UPSTREAM_BRANCH, path: $UPSTREAM_PATH)
    $EMIL_UPSTREAM_REPO (branch: main, path: skills)
    $TASTE_UPSTREAM_REPO (branch: $TASTE_UPSTREAM_BRANCH, path: $TASTE_UPSTREAM_PATH)

${GREEN}本地变换:${NC}
    仅 design-engineering 可发现；全部上游能力按主题保留为参考
    本地自有文件由 tools/skill-sync/interfaces-sync.json 声明，同步不覆盖
    本地手工并入文件的上游输入变化时，同步以退出码 3 中止

EOF
}

main() {
    local check_only=false
    local force_sync=false
    local no_backup=false

    while [[ $# -gt 0 ]]; do
        case $1 in
            -h|--help)
                show_help
                exit 0
                ;;
            -c|--check)
                check_only=true
                shift
                ;;
            -f|--force)
                force_sync=true
                shift
                ;;
            --no-backup)
                no_backup=true
                shift
                ;;
            *)
                log_error "未知选项: $1"
                show_help
                exit 1
                ;;
        esac
    done

    log_info "开始同步 Interfaces skills..."

    check_requirements
    mapfile_owned=()
    while IFS= read -r owned_path; do
        [ -n "$owned_path" ] && mapfile_owned+=("$owned_path")
    done < <(owned_paths)
    OWNED_PATHS=("${mapfile_owned[@]}")
    if [ ${#OWNED_PATHS[@]} -eq 0 ]; then
        log_error "未能读取本地自有路径清单 ($SYNC_JSON)"
        exit 1
    fi
    clone_upstream

    local drift_output=""
    if ! drift_output=$(check_curated_drift 2>&1); then
        log_error "本地自有文件的上游输入已变化，需人工再并入："
        printf '%s\n' "$drift_output" | sed 's/^/    /'
        log_error "本地文件未被修改。完成再并入后运行：bash $0 --force"
        exit 3
    fi

    local has_diff=0
    check_diff || has_diff=$?
    if [ "$has_diff" -gt 1 ]; then
        log_error "生成上游候选失败,本地内容未修改"
        exit "$has_diff"
    fi

    if [ "$check_only" = true ]; then
        if [ $has_diff -eq 0 ]; then
            log_success "没有更新"
            exit 0
        else
            log_info "有更新可用,运行 $0 进行同步"
            exit 1
        fi
    fi

    if [ $has_diff -eq 0 ] && [ "$force_sync" != true ]; then
        exit 0
    fi

    if [ "$force_sync" != true ] && [ -t 0 ]; then
        echo -n "是否继续同步? [y/N] "
        read -r response
        if [[ ! "$response" =~ ^[Yy]$ ]]; then
            log_info "取消同步"
            exit 0
        fi
    fi

    sync_files "$no_backup"
    record_curated_drift

    log_success "同步完成!"
    log_info "建议执行以下命令提交更改:"
    echo ""
    echo "    git add plugins/interfaces/"
    echo "    git-agent commit --no-stage --intent \"sync interfaces skills from the jakubkrehel, emilkowalski and Leonxlnx upstreams\""
    echo ""
}

main "$@"
