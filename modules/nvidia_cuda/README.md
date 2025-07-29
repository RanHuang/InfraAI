# Cuda (include nvidia driver)
```bash
# cuda
sudo bash cuda_12.6.3_560.35.05_linux.run --silent --override --toolkit
export PATH='/usr/local/cuda/bin':$PATH
nvcc --version

ls -alh /usr/local/cuda
```
- `--silent`: 这个选项使得安装过程在无交互模式下运行，也就是说，安装过程中不会有任何提示或者问题需要你手动回答。
- `--toolkit`: 这个选项表示你只想安装 CUDA Toolkit，不包括驱动程序和示例。如果你想安装全部内容，可以省略这个选项。
- `--override`: 这个选项表示你想忽略所有的兼容性检查。
```bash
cat /usr/local/cloud-monitor-agent/config.yaml | grep -i gpu
```
# NVIDIA Driver
```bash
# driver
## 安装NVIDIA显卡驱动前需要禁止系统自带显卡驱动nouveau
cat << EOF | sudo tee /etc/modprobe.d/blacklist-nouveau.conf
blacklist nouveau
options nouveau modeset=0
EOF
cat /etc/modprobe.d/blacklist-nouveau.conf
## 安装驱动
sudo bash NVIDIA-Linux-x86_64-560.35.03.run -no-x-check -no-nouveau-check -no-opengl-files --silent
nvidia-smi
```
# FAQ
## This driver does not support kernels older than Linux 4.15!
```json
In file included from /tmp/selfgz26790/NVIDIA-Linux-x86_64-560.35.03/kernel-open/nvidia/nvlink_linux.c:30:0:
/tmp/selfgz26790/NVIDIA-Linux-x86_64-560.35.03/kernel-open/common/inc/nv-linux.h:64:2: error: #error "This driver does not support kernels older than Linux 4.15!"
 #error "This driver does not support kernels older than Linux 4.15!"
```
* cuda version >= 12.6 的安装包不支持 kernel < 4.15
* CentOS 7(Kernel 3.10) 需安装 cuda 12.4 的驱动包