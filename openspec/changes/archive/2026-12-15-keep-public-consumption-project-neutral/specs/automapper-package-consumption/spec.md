## MODIFIED Requirements

### Requirement: 统一源码线只使用核准的映射三包

10.6 统一源码线 SHALL 以 AutoMapper 16.2.0 和 AutoMapper.Collection 13.0.0 为兼容基线，使用独立定号的 Du.AutoMapper、Du.AutoMapper.Collection 及唯一的 Du.Abp.AutoMapper。默认 14/11 与统一 16/13 必须共用经典仓的同一适配器工程。历史产品组合只按原锁和原提交复验。

#### Scenario: 确认衍生与修复依据

- **WHEN** 拟衍生源码、改包或对外提供源码与二进制
- **THEN** 分组件和操作确认对应版本的来源、许可路径、适用条件与允许范围。缺少依据就暂停相应操作，不能从应用使用资格推断独立框架分发权
- **AND** 放行前逐项关联 GHSA-6vhm-j9h7-f9gh 和 GHSA-gpwp-5797-mjff 的修复来源、补丁条件、实际包与加载文件摘要及行为回归。缺证不得放行，16.3.0 仅作修复对照

#### Scenario: 从唯一适配器消费新组合

- **WHEN** 从空缓存只直接安装新线 Du.Abp.AutoMapper
- **THEN** 适配器精确引用同批 Du.Abp、Du.AutoMapper 和 Du.AutoMapper.Collection，集合包精确引用该引擎。三份 DLL 的包内资产、输出与实际加载分别相符，跨加载上下文各仅一个实例
- **AND** 原有配置、Castle、静态入口、同实例更新、集合按键保留及关系型投影均验证通过。出现官方原包、任何非核准适配器、版本漂移或第二提供方时返回非零并给出路径
