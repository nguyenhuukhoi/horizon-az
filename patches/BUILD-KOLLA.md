# Build Horizon 2026.1 với MyCloud và AZ quota

Chạy trên máy có Docker và `kolla-build`. Cần quyền push vào registry của bạn.
Các lệnh clone HEAD mới nhất của hai nhánh tại thời điểm chạy.

## 1. Clone và áp patch

```bash
mkdir -p ~/hz-online
cd ~/hz-online
git clone -b stable/2026.1 https://opendev.org/openstack/horizon.git horizon
git clone -b mycloud-2026.1-r1 https://github.com/nguyenhuukhoi/horizon-az.git horizon-az

./horizon-az/patches/apply.sh --check horizon
./horizon-az/patches/apply.sh horizon

cd horizon
git add -A -- . ':!.mycloud-patches.applied'
git diff --cached --check
git rev-parse --short HEAD
git -C ../horizon-az rev-parse --short HEAD
```

Nếu `--check` báo lỗi, dừng lại và cập nhật patch trước khi build. Hai lệnh
`rev-parse` in SHA của Horizon và MyCloud để ghi lại bản đã build. Bước `git add`
cần thiết vì `pbr` chỉ đóng gói những file Git đã biết.

### 1.1. Chép patch login lên máy build

Patch login `mycloud-2026.1-r1-f-login.patch` hiện nằm ngoài Git. Chép file
patch từ máy đang giữ nó sang thư mục `~/hz-online/` trên máy build. Ví dụ:

```bash
scp /path/to/mycloud-2026.1-r1-f-login.patch user@build-host:~/hz-online/
```

### 1.2. Áp patch login vào Horizon đã có MyCloud r1

Chạy trên máy build, sau khi hoàn tất bước 1. Nếu `git apply --check` báo lỗi,
dừng lại và kiểm tra cây Horizon trước khi áp patch:

```bash
cd ~/hz-online/horizon
git apply --check ../mycloud-2026.1-r1-f-login.patch
git apply ../mycloud-2026.1-r1-f-login.patch

git add -A -- . ':!.mycloud-patches.applied'
git diff --cached --check
git status --short
```

Lần `git add` này bổ sung template và hai logo mới của patch login vào Git index
để `pbr` đóng gói chúng. Nó không tạo commit và không push mã nguồn.

### 1.3. Sửa Filter của Project Members và Project Groups

Commit `49fcc5c25` sửa CSS trong nhánh MyCloud, nhưng `apply.sh` vẫn dùng bản
`01-theme-mycloud.patch` cũ. Sau bước 1.2, áp cùng sửa lỗi vào cây Horizon dùng
để build. Lệnh sau kiểm tra đúng đoạn CSS trước khi thay và có thể chạy lại:

```bash
cd ~/hz-online/horizon
python3 - <<'PY'
from pathlib import Path

path = Path('openstack_dashboard/themes/mycloud/static/_styles.scss')
source = path.read_text()
old = '''.membership .members > ul.btn-group,
.membership .available_members > ul.btn-group {
  display: flex !important;
  align-items: center !important;
}'''
new = '''.membership .members > ul.btn-group,
.membership .available_members > ul.btn-group {
  // Quicksearch hides nonmatching rows with an inline display:none.
  display: flex;
  align-items: center !important;
}'''
if source.count(old) == 1:
    path.write_text(source.replace(old, new, 1))
elif source.count(new) != 1:
    raise SystemExit('Membership CSS differs; inspect it before building')
PY

git add -- openstack_dashboard/themes/mycloud/static/_styles.scss
git diff --cached --check
```

Sửa này áp dụng cho cả danh sách User và Group vì hai bước dùng cùng CSS.
Không cần chép patch Filter riêng lên máy build.

## 2. Build và push image

Đặt `REGISTRY` thành địa chỉ registry của bạn. Nếu cần proxy để build, thiết
lập `http_proxy` và `https_proxy` trong shell trước khi chạy.

```bash
cd ~/hz-online
REGISTRY=registry.example.com
TAG="2026.1-ubuntu-noble-mycloud-$(date +%Y%m%d-%H%M%S)"
IMAGE="$REGISTRY/openstack.kolla/horizon:$TAG"

cat > kolla-build.conf <<EOF
[DEFAULT]
base = ubuntu
base_tag = noble
namespace = openstack.kolla
registry = $REGISTRY
tag = $TAG
[horizon]
type = local
location = $HOME/hz-online/horizon
EOF

kolla-build --config-file kolla-build.conf --docker-healthchecks \
  --use-dumb-init \
  --build-args "http_proxy:${http_proxy:-},https_proxy:${https_proxy:-}" \
  '^horizon$'

docker image inspect "$IMAGE" --format '{{.Id}}'
docker push "$IMAGE"
echo "$IMAGE"
```

Lần build này tạo cả image cha cần thiết. Muốn dùng lại image cha đã có, gắn
cùng `$TAG` cho `base` và `openstack-base`, rồi thêm `--skip-parents` vào lệnh
`kolla-build`. Mỗi lần build dùng tag mới để có thể quay lại image trước.

Khi triển khai bằng Kolla-Ansible, đặt `horizon_tag` bằng giá trị `$TAG` đã in,
chạy `kolla-ansible pull`, rồi `kolla-ansible deploy --tags horizon` theo cấu
hình cluster của bạn.
