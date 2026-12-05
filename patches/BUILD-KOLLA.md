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

Trang login FPT Telecom đã nằm trong `01-theme-mycloud.patch`. Bước 1 ở trên
đã áp dụng đầy đủ; không cần chép hoặc áp thêm patch login riêng. Nếu đang dùng
cây Horizon đã áp patch login ngoài Git trước đây, hãy tạo cây clone mới trước
khi chạy lại `apply.sh`.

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
