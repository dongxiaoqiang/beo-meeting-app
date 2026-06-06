<template>
  <!-- 会议详情页，对应旧系统 meetings/detail.html，包含 Topic、附件、材料 Review 和会议纪要。 -->
  <section class="page legacy-detail-page" :class="{ 'is-loading': loading }">
    <div class="card">
      <div class="page-header" style="margin-bottom: 0;">
        <div>
          <h1>
            <el-icon class="legacy-icon icon-title"><Calendar /></el-icon>
            {{ detail?.meeting.meeting_no || '会议详情' }}
            <span v-if="detail?.meeting.status" class="badge" :class="detail.meeting.status">
              {{ statusText(detail.meeting.status) }}
            </span>
          </h1>
          <p class="muted">
            {{ detail?.meeting.title || '-' }} |
            {{ meetingTimeText(detail?.meeting) }} |
            {{ detail?.meeting.location_text || '-' }} |
            主持人：{{ detail?.meeting.host_text || '-' }}
          </p>
        </div>
        <div class="page-header-actions">
          <button class="btn btn-outline copilot-header-trigger" type="button" title="打开 Copilot" @click="openCopilot">
            <el-icon class="legacy-icon"><MagicStick /></el-icon> Copilot
          </button>
          <button v-if="canEnterDetailEdit" class="btn btn-outline" type="button" @click="toggleDetailEditMode">
            <el-icon class="legacy-icon"><Edit /></el-icon> {{ detailEditMode ? '退出编辑' : '编辑模式' }}
          </button>
          <button v-if="canReviewMeeting && detail?.meeting.status === 'preparing'" class="btn btn-outline" type="button" @click="runMeetingAction('lock_agenda')">
            锁定议程
          </button>
          <button v-if="canReviewMeeting && detail?.meeting.status === 'agenda_locked'" class="btn btn-outline" type="button" @click="runMeetingAction('unlock_agenda')">
            解锁议程
          </button>
          <button v-if="canReviewMeeting && detail?.meeting.status === 'agenda_locked'" class="btn btn-success" type="button" @click="runMeetingAction('start_meeting')">
            开始会议
          </button>
          <button v-if="canReviewMeeting && detail?.meeting.status === 'in_progress'" class="btn btn-success" type="button" @click="runMeetingAction('end_meeting')">
            结束会议
          </button>
          <button v-if="canReviewMeeting && ['draft', 'preparing', 'agenda_locked'].includes(detail?.meeting.status || '')" class="btn btn-secondary" type="button" @click="runMeetingAction('cancel_meeting')">
            取消会议
          </button>
          <RouterLink v-if="canOpenLiveMode" class="btn btn-outline" :to="`/meetings/${detail?.meeting.meeting_no}/live`">
            <el-icon class="legacy-icon"><Calendar /></el-icon> 会中模式
          </RouterLink>
          <RouterLink class="btn btn-secondary" to="/meetings">
            <el-icon class="legacy-icon"><Back /></el-icon> 返回列表
          </RouterLink>
        </div>
      </div>
      <div v-if="detail?.meeting" class="meeting-time-strip">
        <span>计划 {{ meetingTimeText(detail.meeting) }}</span>
        <span>材料截止 {{ formatDateTime(detail.meeting.material_deadline_at) }}</span>
        <span>Review 截止 {{ formatDateTime(detail.meeting.review_deadline_at) }}</span>
        <span>计划锁定 {{ formatDateTime(detail.meeting.agenda_lock_deadline_at) }}</span>
        <span v-if="detail.meeting.agenda_locked_at">实际锁定 {{ formatDateTime(detail.meeting.agenda_locked_at) }}</span>
      </div>
      <div v-if="detail?.meeting.participant_users?.length" class="meeting-participant-strip">
        <span class="muted">参会人</span>
        <span v-for="user in detail.meeting.participant_users" :key="user.id" class="scope-chip">{{ participantLabel(user) }}</span>
      </div>
    </div>

    <div v-if="detail?.meeting" class="card meeting-readiness-card">
      <div class="card-title-action">
        <div class="card-title"><el-icon class="legacy-icon"><Checked /></el-icon> 会前准备检查</div>
        <span class="badge" :class="`readiness-${detail.readiness.status_key}`">{{ detail.readiness.status_label }} {{ detail.readiness.score }}%</span>
      </div>
      <div class="meeting-check-grid">
        <div v-for="item in preparationChecks" :key="item.key" class="meeting-check-item" :class="{ done: item.done, risk: !item.done }">
          <strong>{{ item.done ? '已完成' : '待补齐' }}</strong>
          <span>{{ item.label }}</span>
          <small>{{ item.hint }}</small>
        </div>
      </div>
    </div>

    <div v-if="canApprovePendingTopics && pendingTopics.length" class="card">
      <div class="card-title"><el-icon class="legacy-icon"><Checked /></el-icon> 待审批 Topic</div>
      <div class="approval-list">
        <div
          v-for="topic in pendingTopics"
          :key="topic.id"
          class="approval-row"
          :class="{ active: selectedTopic?.id === topic.id }"
        >
          <div>
            <strong>{{ topic.title }}</strong>
            <span v-if="selectedTopic?.id === topic.id" class="badge submitted">查看中</span>
            <div class="muted">
              {{ topic.procurement_scope || 'IDP' }} |
              {{ topic.category || '未分类' }} |
              {{ topic.owner || '未指定' }} |
              申请加入 {{ detail?.meeting.meeting_no || '-' }} |
              附件 {{ topic.attachments?.length || 0 }}
            </div>
            <p v-if="topic.background">{{ topic.background }}</p>
          </div>
          <div class="split-actions">
            <button class="btn btn-outline btn-sm" type="button" @click="selectTopic(topic)">
              <el-icon class="legacy-icon"><View /></el-icon> 查看详情
            </button>
            <button class="btn btn-success btn-sm" type="button" @click="approvePendingTopic(topic)">
              <el-icon class="legacy-icon"><Check /></el-icon> 通过
            </button>
            <form class="split-actions" @submit.prevent="rejectPendingTopic(topic)">
              <input v-model="rejectComments[topic.id]" name="review_comment" placeholder="驳回原因" />
              <button class="btn btn-secondary btn-sm" type="submit">
                <el-icon class="legacy-icon"><Close /></el-icon> 驳回
              </button>
            </form>
          </div>
        </div>
      </div>
    </div>

    <div class="detail-layout">
      <div class="detail-sidebar">
        <div id="topic-list-card" class="card">
          <div class="card-title card-title-action">
            <span><el-icon class="legacy-icon"><List /></el-icon> Topic 列表</span>
            <button
              v-if="detailEditMode && canManageMeetingAgenda"
              id="open-topic-create-modal"
              class="icon-btn icon-btn-success"
              type="button"
              aria-label="新增 Topic"
              title="新增 Topic"
              @click="openTopicDialog"
            >
              +
            </button>
          </div>
          <div class="topic-list topic-sortable">
            <div
              v-for="topic in approvedTopics"
              :key="topic.id"
              class="topic-item-wrap"
              :data-topic-id="topic.id"
              :data-topic-duration="topic.duration_minutes"
              :draggable="detailEditMode && canManageMeetingAgenda"
            >
              <button
                class="topic-item"
                :class="{ active: selectedTopic?.id === topic.id && viewMode !== 'minutes' }"
                type="button"
                @click="selectTopic(topic)"
              >
                <strong>{{ topic.title }}</strong>
              </button>
              <div class="topic-item-footer">
                <div class="topic-timer readonly" :class="topicDurationClass(topic)" :data-topic-id="topic.id" :data-topic-duration="topic.duration_minutes">
                  <span class="topic-timer-button" :title="topicDurationTitle(topic)">
                    <span class="topic-timer-remaining">{{ topicDurationText(topic) }}</span>
                  </span>
                </div>
                <div class="topic-item-status">
                  <span class="badge" :class="topic.workflow_status !== 'approved' ? topic.workflow_status : topicStatusClass(topic.status)">
                    {{ topic.workflow_status !== 'approved' ? workflowText(topic.workflow_status) : topicStatusText(topic.status) }}
                  </span>
                </div>
              </div>
              <form v-if="detailEditMode && canManageMeetingAgenda" class="topic-delete-form" @submit.prevent="removeTopic(topic)">
                <button class="topic-delete-icon" type="submit" aria-label="删除 Topic" title="删除 Topic">×</button>
              </form>
            </div>
            <p v-if="!approvedTopics.length" class="muted">暂无可见 Topic</p>
          </div>
          <div v-if="detailEditMode && canManageMeetingAgenda" id="topic-sort-status" class="topic-sort-status" aria-live="polite"></div>
        </div>

        <div id="minutes-list-card" class="card">
          <div class="card-title"><el-icon class="legacy-icon"><Memo /></el-icon> 会议纪要</div>
          <div class="topic-list">
            <div class="topic-item-wrap">
              <button
                class="topic-item"
                :class="{ active: viewMode === 'minutes' }"
                type="button"
                @click="selectMinutes"
              >
                <strong>本场会议纪要</strong>
              </button>
              <div class="topic-item-footer minutes-item-footer">
                <span class="badge" :class="minutesRecorded ? 'ready' : 'pending'">
                  {{ minutesRecorded ? '已记录' : '未记录' }}
                </span>
              </div>
            </div>
          </div>
        </div>
      </div>

      <div class="detail-main">
        <div v-if="viewMode === 'minutes'" id="minutes-card" class="card">
          <div class="card-title-action">
            <div class="card-title"><el-icon class="legacy-icon"><Memo /></el-icon> 会议纪要</div>
            <span v-if="detailEditMode && canEditMinutes" class="badge ready">整体编辑中</span>
          </div>
          <form v-if="detailEditMode && canEditMinutes" @submit.prevent="saveMinutes">
            <div class="grid grid-2">
              <div class="form-group">
                <label>Summary</label>
                <textarea v-model="minutesForm.summary"></textarea>
              </div>
              <div class="form-group">
                <label>Decisions</label>
                <textarea v-model="minutesForm.decisions"></textarea>
              </div>
            </div>
            <div class="form-group">
              <label>Action Items</label>
              <textarea v-model="minutesForm.action_items"></textarea>
            </div>
            <button class="btn btn-success" type="submit"><el-icon class="legacy-icon"><Check /></el-icon> 保存纪要</button>
          </form>
          <div v-else-if="detail?.minutes" class="readonly-topic">
            <dl>
              <dt>Summary</dt><dd>{{ detail.minutes.summary || '-' }}</dd>
              <dt>Decisions</dt><dd>{{ detail.minutes.decisions || '-' }}</dd>
              <dt>Action Items</dt><dd>{{ detail.minutes.action_items || '-' }}</dd>
            </dl>
          </div>
          <p v-else class="muted">本场会议暂无纪要。</p>

          <div class="followup-command-bar">
            <button v-if="detailEditMode && canManageFollowup" class="btn btn-outline btn-sm" type="button" @click="followupQuickMode = followupQuickMode === 'decision' ? '' : 'decision'">
              <el-icon class="legacy-icon"><Checked /></el-icon> 快速记录决议
            </button>
            <button v-if="detailEditMode && canManageFollowup" class="btn btn-outline btn-sm" type="button" @click="followupQuickMode = followupQuickMode === 'action' ? '' : 'action'">
              <el-icon class="legacy-icon"><Memo /></el-icon> 快速创建行动项
            </button>
            <span v-if="!detailEditMode && canManageFollowup" class="muted">进入编辑模式后可新增决议和行动项。</span>
            <span v-if="detailEditMode && isMeetingCompleted" class="muted">会议已完成，编辑模式仅开放纪要、决议和行动项。</span>
          </div>

          <form v-if="detailEditMode && canManageFollowup && followupQuickMode === 'decision'" class="followup-quick-form" @submit.prevent="createDecision">
            <select v-model.number="decisionForm.topic_id">
              <option :value="null">会议级决议</option>
              <option v-for="topic in approvedTopics" :key="topic.id" :value="topic.id">{{ topic.title }}</option>
            </select>
            <input v-model="decisionForm.result" placeholder="结果，如通过/待补充" />
            <textarea v-model="decisionForm.content" placeholder="记录现场决议"></textarea>
            <button class="btn btn-success btn-sm" type="submit">保存决议</button>
          </form>

          <form v-if="detailEditMode && canManageFollowup && followupQuickMode === 'action'" class="followup-quick-form action-form-grid" @submit.prevent="createActionItem">
            <select v-model.number="actionItemForm.topic_id">
              <option :value="null">会议级行动项</option>
              <option v-for="topic in approvedTopics" :key="topic.id" :value="topic.id">{{ topic.title }}</option>
            </select>
            <input v-model="actionItemForm.title" placeholder="行动项标题" />
            <UserRemoteSelect v-model="actionItemForm.owner_user_id" empty-text="不指定系统用户" @selected="syncActionOwnerFromSelected" />
            <input v-model="actionItemForm.owner" placeholder="负责人文本" />
            <input v-model="actionItemForm.due_at" type="datetime-local" />
            <textarea v-model="actionItemForm.description" placeholder="补充说明"></textarea>
            <button class="btn btn-success btn-sm" type="submit">创建行动项</button>
          </form>

          <div class="meeting-followup-grid redesigned-followup-grid">
            <section class="followup-panel">
              <div class="card-title compact-title"><el-icon class="legacy-icon"><Checked /></el-icon> Topic 决议</div>
              <div class="followup-topic-groups">
                <div v-for="group in decisionGroups" :key="group.key" class="followup-topic-group">
                  <div class="followup-group-title">
                    <strong>{{ group.title }}</strong>
                    <span class="badge">{{ group.items.length }} 条</span>
                  </div>
                  <div v-for="item in group.items" :key="item.id" class="followup-item decision-card">
                    <div>
                      <strong>{{ item.result || 'recorded' }}</strong>
                      <small>{{ formatDateTime(item.created_at) }}</small>
                    </div>
                    <span class="badge ready">{{ item.result || 'recorded' }}</span>
                    <p>{{ item.content }}</p>
                  </div>
                </div>
                <p v-if="!(detail?.decisions || []).length" class="muted">暂无结构化决议。</p>
              </div>
            </section>

            <section class="followup-panel">
              <div class="card-title compact-title"><el-icon class="legacy-icon"><Memo /></el-icon> 行动项追踪</div>
              <div class="action-status-list">
                <section v-for="column in actionColumns" :key="column.key" class="action-status-section">
                  <div class="action-column-title">
                    <strong>{{ column.title }}</strong>
                    <span>{{ column.items.length }}</span>
                  </div>
                  <div class="action-status-items">
                    <article v-for="item in column.items" :key="item.id" class="action-detail-card">
                      <div class="action-detail-head">
                        <div>
                          <strong>{{ item.title }}</strong>
                          <small>{{ topicTitle(item.topic_id) }} · {{ item.owner || '未指定负责人' }}</small>
                        </div>
                        <span class="badge" :class="item.status">{{ actionStatusText(item.status) }}</span>
                      </div>
                      <p>{{ item.description || '暂无补充说明' }}</p>
                      <div class="action-detail-meta">
                        <span>截止 {{ formatDateTime(item.due_at) }}</span>
                      </div>
                      <form v-if="canUpdateActionStatus(item)" class="followup-inline-actions" @submit.prevent="updateActionItemStatus(item)">
                        <select v-model="actionItemStatusDrafts[item.id]">
                          <option value="todo">待处理</option>
                          <option value="doing">进行中</option>
                          <option value="done">已完成</option>
                          <option value="overdue">已逾期</option>
                          <option value="closed">已关闭</option>
                        </select>
                        <button class="btn btn-outline btn-sm" type="submit">保存状态</button>
                      </form>
                    </article>
                    <p v-if="!column.items.length" class="muted">暂无</p>
                  </div>
                </section>
                <p v-if="!(detail?.action_items || []).length" class="muted">暂无行动项。</p>
              </div>
            </section>
          </div>
        </div>

        <template v-else-if="selectedTopic">
          <div id="topic-info-card" class="card">
            <div class="card-title-action">
              <div class="card-title"><el-icon class="legacy-icon"><InfoFilled /></el-icon> Topic 信息</div>
              <span v-if="detailEditMode && canEditSelected" class="badge ready">整体编辑中</span>
            </div>
            <p v-if="detailEditMode && isMeetingCompleted" class="meeting-lock-note">
              会议已完成，Topic 基础信息、附件和材料 Review 已归档；请在会议纪要中维护纪要、决议和行动项。
            </p>
            <form v-if="detailEditMode && canEditSelected" @submit.prevent="saveSelectedTopic">
              <div class="grid grid-3">
                <div class="form-group">
                  <label>Topic 标题</label>
                  <input v-model="topicEditForm.title" name="title" required />
                </div>
                <div class="form-group">
                  <label>类别</label>
                  <select v-model="topicEditForm.category" name="category">
                    <option v-for="option in topicCategoryOptions" :key="option" :value="option">{{ option }}</option>
                  </select>
                </div>
                <div class="form-group">
                  <label>采购方向</label>
                  <select v-model="topicEditForm.procurement_scope" name="procurement_scope">
                    <option v-for="option in procurementScopeOptions" :key="option" :value="option">{{ option }}</option>
                  </select>
                </div>
                <div class="form-group">
                  <label>汇报人</label>
                  <input v-model="topicEditForm.owner" name="owner" />
                </div>
                <div class="form-group">
                  <label>汇报时长</label>
                  <div class="duration-stepper duration-stepper-integrated" :aria-label="`汇报时长 ${topicEditForm.duration_minutes} 分钟`">
                    <button type="button" class="duration-stepper-button" aria-label="减少 5 分钟" @click="changeEditDuration(-5)">-</button>
                    <input v-model.number="topicEditForm.duration_minutes" name="duration_minutes" type="text" inputmode="numeric" pattern="[0-9]*" aria-label="汇报时长分钟数" />
                    <button type="button" class="duration-stepper-button" aria-label="增加 5 分钟" @click="changeEditDuration(5)">+</button>
                    <span class="duration-stepper-unit">分钟</span>
                  </div>
                </div>
                <div class="form-group">
                  <label>汇报顺序</label>
                  <div class="topic-order-display">第 {{ selectedTopic.present_order }} 个汇报</div>
                </div>
                <div class="form-group">
                  <label>状态</label>
                  <select v-model="topicEditForm.status" name="status">
                    <option value="pending">待准备</option>
                    <option value="ready">已就绪</option>
                    <option value="presented">已汇报</option>
                  </select>
                </div>
              </div>
              <div class="grid grid-2">
                <div class="form-group">
                  <label>背景</label>
                  <textarea v-model="topicEditForm.background" name="background" placeholder="输入采购背景、现状或问题"></textarea>
                </div>
                <div class="form-group">
                  <label>目的</label>
                  <textarea v-model="topicEditForm.purpose" name="purpose" placeholder="输入本次汇报需要达成的目标"></textarea>
                </div>
              </div>
              <button class="btn btn-success" type="submit"><el-icon class="legacy-icon"><Check /></el-icon> 保存 Topic</button>
            </form>
            <div v-else class="readonly-topic">
              <div class="topic-view-hero">
                <div>
                  <h2>{{ selectedTopic.title }}</h2>
                  <div class="topic-view-tags">
                    <span class="badge">{{ selectedTopic.category || '提案' }}</span>
                    <span class="badge">{{ selectedTopic.procurement_scope || 'IDP' }}</span>
                    <span class="badge" :class="topicStatusClass(selectedTopic.status)">{{ displayTopicStatus(selectedTopic) }}</span>
                  </div>
                </div>
                <div class="topic-view-metric">
                  <span>计划汇报时长</span>
                  <strong>{{ selectedTopic.duration_minutes }}</strong>
                  <small>分钟</small>
                </div>
              </div>
              <dl>
                <dt>汇报人</dt><dd>{{ selectedTopic.owner || '-' }}</dd>
                <dt>汇报顺序</dt><dd>第 {{ selectedTopic.present_order || '-' }} 个汇报</dd>
                <dt>附件数量</dt><dd>{{ selectedTopic.attachments?.length || 0 }} 个</dd>
                <dt>材料完整度</dt><dd>{{ selectedReadiness.score }}% · {{ selectedReadiness.missing?.length ? `缺 ${selectedReadiness.missing.join('、')}` : '无明显缺口' }}</dd>
                <dt>背景</dt><dd>{{ selectedTopic.background || '-' }}</dd>
                <dt>目的</dt><dd>{{ selectedTopic.purpose || '-' }}</dd>
                <dt>最近 Review</dt><dd>{{ latestReview ? `${reviewResultText(latestReview.result)} · ${latestReview.score} 分 · ${latestReview.summary || '-'}` : '暂无 Review' }}</dd>
              </dl>
            </div>
          </div>

          <div id="topic-attachments-card" class="card">
            <div class="card-title"><el-icon class="legacy-icon"><Paperclip /></el-icon> Topic 附件</div>
            <form v-if="detailEditMode && canEditSelected" class="draft-upload-form" enctype="multipart/form-data">
              <input
                id="meeting-topic-attachment-file"
                ref="fileInput"
                class="visually-hidden-file"
                type="file"
                name="file"
                required
                @change="onFileChange"
              />
              <label class="file-upload-shell" for="meeting-topic-attachment-file">
                <span class="file-upload-button"><el-icon class="legacy-icon"><Upload /></el-icon> 上传</span>
                <span class="file-upload-name" data-empty="未选择任何文件">{{ selectedFileName || '未选择任何文件' }}</span>
              </label>
            </form>
            <p v-if="detailEditMode && canEditSelected" class="muted" style="margin-top: 8px;">支持 PPT、Word、PDF、Excel、PNG、JPG。PPT、PDF 和图片可直接预览。</p>
            <div class="attachment-list">
              <div v-for="attachment in selectedTopic.attachments || []" :key="attachment.id" class="attachment-row">
                <div>
                  <strong>{{ attachment.original_filename }}</strong>
                  <div class="muted">{{ (attachment.effective_file_type || attachment.file_type || 'FILE').toUpperCase() }} | {{ formatSize(attachment.file_size) }}</div>
                </div>
                <div class="split-actions">
                  <button
                    v-if="attachment.can_preview_inline"
                    class="btn btn-outline btn-sm attachment-preview-button"
                    type="button"
                    @click="previewAttachment(attachment)"
                  >
                    <el-icon class="legacy-icon"><View /></el-icon> 预览
                  </button>
                  <a class="btn btn-sm" :href="attachmentDownloadUrl(attachment.id)" target="_blank" rel="noreferrer">
                    <el-icon class="legacy-icon"><Download /></el-icon> 下载
                  </a>
                  <button v-if="detailEditMode && canEditSelected" class="btn btn-secondary btn-sm" type="button" @click="removeAttachment(attachment)">
                    <el-icon class="legacy-icon"><Delete /></el-icon> 删除
                  </button>
                </div>
              </div>
              <p v-if="!selectedTopic.attachments?.length" class="muted">还没有上传附件。</p>
            </div>
          </div>

          <div id="topic-material-review-card" class="card">
            <div class="card-title"><el-icon class="legacy-icon"><Checked /></el-icon> 材料 Review</div>
            <div class="review-summary">
              <div class="readiness-cell">
                <div class="readiness-line">
                  <strong>{{ selectedReadiness.score }}%</strong>
                  <span class="badge" :class="selectedReadiness.review_passed ? 'readiness-ready' : 'readiness-preparing'">
                    {{ selectedReadiness.review_passed ? '材料已通过' : '待 Review' }}
                  </span>
                </div>
                <div class="readiness-bar"><span :style="{ width: `${selectedReadiness.score}%` }"></span></div>
                <div class="muted">缺口：{{ selectedReadiness.missing?.length ? selectedReadiness.missing.join('、') : '无' }}</div>
              </div>
              <div v-if="latestReview" class="readonly-topic">
                <dl>
                  <dt>最近来源</dt><dd>{{ reviewSourceText(latestReview.source) }}</dd>
                  <dt>最近结果</dt><dd>{{ reviewResultText(latestReview.result) }} | {{ latestReview.score }} 分</dd>
                  <dt>Review 总结</dt><dd>{{ latestReview.summary || '-' }}</dd>
                  <dt>问题</dt><dd>{{ latestReview.issues || '-' }}</dd>
                  <dt>建议</dt><dd>{{ latestReview.suggestions || '-' }}</dd>
                </dl>
                <details v-if="latestReview.source === 'ai' && latestReview.knowhow_snapshot?.length" class="knowhow-snapshot">
                  <summary class="muted">本次 AI Review 参考了 {{ latestReview.knowhow_snapshot.length }} 条 know-how（点击展开）</summary>
                  <ul class="knowhow-snapshot-list">
                    <li v-for="(entry, index) in latestReview.knowhow_snapshot" :key="index">
                      <span class="badge">{{ String(entry.scope || '-') }}</span> {{ String(entry.content || '') }}
                    </li>
                  </ul>
                </details>
              </div>
              <p v-else class="muted">暂无材料 Review。Hoster 可先手动 Review，AI Review 后续复用智枢配置。</p>
            </div>

            <form v-if="detailEditMode && canEditMaterialReview" class="review-form" @submit.prevent="saveMaterialReview">
              <div class="grid grid-3">
                <div class="form-group">
                  <label>Review 结果</label>
                  <select v-model="materialReviewForm.result">
                    <option value="approved">通过材料</option>
                    <option value="needs_revision">要求补充</option>
                  </select>
                </div>
                <div class="form-group">
                  <label>评分</label>
                  <input v-model.number="materialReviewForm.score" type="number" min="0" max="100" />
                </div>
                <div class="form-group">
                  <label>Review 来源</label>
                  <input value="Hoster" readonly />
                </div>
              </div>
              <div class="grid grid-3">
                <div class="form-group">
                  <label>总结</label>
                  <textarea v-model="materialReviewForm.summary"></textarea>
                </div>
                <div class="form-group">
                  <label>问题</label>
                  <textarea v-model="materialReviewForm.issues"></textarea>
                </div>
                <div class="form-group">
                  <label>建议</label>
                  <textarea v-model="materialReviewForm.suggestions"></textarea>
                </div>
              </div>
              <div class="split-actions">
                <button class="btn btn-success" type="submit"><el-icon class="legacy-icon"><Check /></el-icon> 保存 Review</button>
                <button class="btn btn-outline" type="button" :disabled="reviewLoadingTopicId === selectedTopic.id" @click="runAIReview(selectedTopic)">
                  <el-icon class="legacy-icon"><MagicStick /></el-icon> AI Review
                </button>
              </div>
            </form>
          </div>
        </template>

        <div v-else class="card">
          <p class="muted">请选择左侧 Topic。</p>
        </div>
      </div>
    </div>

    <div id="topic-create-modal" class="preview-modal" :class="{ open: topicDialog }" :aria-hidden="!topicDialog">
      <div class="preview-modal-backdrop" @click="topicDialog = false"></div>
      <div class="preview-modal-dialog compact-modal topic-create-modal" role="dialog" aria-modal="true" aria-labelledby="topic-create-title">
        <div class="preview-modal-header">
          <div>
            <div class="preview-modal-kicker">Topic</div>
            <h2 id="topic-create-title">新增 Topic</h2>
          </div>
          <button class="btn btn-secondary btn-sm" type="button" @click="topicDialog = false"><span class="legacy-icon">×</span> 关闭</button>
        </div>
        <form class="modal-form" @submit.prevent="createTopic">
          <!-- 旧系统新增 Topic 弹窗为纵向表单，不使用两列网格，避免字段和操作按钮错位。 -->
          <div class="form-group">
            <label>Topic 标题</label>
            <input v-model="topicForm.title" name="title" placeholder="例如：办公用品采购" required />
          </div>
          <div class="form-group">
            <label>类别</label>
            <select v-model="topicForm.category" name="category">
              <option v-for="option in topicCategoryOptions" :key="option" :value="option">{{ option }}</option>
            </select>
          </div>
          <div class="form-group">
            <label>采购方向</label>
            <select v-model="topicForm.procurement_scope" name="procurement_scope">
              <option v-for="option in procurementScopeOptions" :key="option" :value="option">{{ option }}</option>
            </select>
          </div>
          <div class="form-group">
            <label>汇报人</label>
            <input v-model="topicForm.owner" name="owner" placeholder="Topic presenter" />
          </div>
          <div class="form-group">
            <label>汇报时长</label>
            <div class="duration-stepper duration-stepper-integrated" :aria-label="`汇报时长 ${topicForm.duration_minutes} 分钟`">
              <button type="button" class="duration-stepper-button" aria-label="减少 5 分钟" @click="changeCreateDuration(-5)">-</button>
              <input v-model.number="topicForm.duration_minutes" name="duration_minutes" type="text" inputmode="numeric" pattern="[0-9]*" aria-label="汇报时长分钟数" />
              <button type="button" class="duration-stepper-button" aria-label="增加 5 分钟" @click="changeCreateDuration(5)">+</button>
              <span class="duration-stepper-unit">分钟</span>
            </div>
          </div>
          <div class="modal-actions">
            <button class="btn btn-secondary" type="button" @click="topicDialog = false">取消</button>
            <button class="btn btn-success" type="submit"><el-icon class="legacy-icon"><Plus /></el-icon> 添加 Topic</button>
          </div>
        </form>
      </div>
    </div>

    <div id="attachment-preview-modal" class="preview-modal" :class="{ open: previewDialog.open }" :aria-hidden="!previewDialog.open">
      <div class="preview-modal-backdrop" @click="closePreview"></div>
      <div class="preview-modal-dialog" role="dialog" aria-modal="true" aria-labelledby="attachment-preview-title" data-resizable-preview="1">
        <div class="preview-modal-header">
          <div>
            <div class="preview-modal-kicker">附件预览</div>
            <h2 id="attachment-preview-title">{{ previewDialog.filename || '预览' }}</h2>
          </div>
          <div v-if="selectedTopic" class="preview-topic-timer" :class="topicDurationClass(selectedTopic)">
            <span class="preview-topic-name">{{ selectedTopic.title }}</span>
            <span class="topic-timer-button preview-topic-timer-button readonly" :title="topicDurationTitle(selectedTopic)">
              <span class="topic-timer-remaining">{{ topicDurationText(selectedTopic) }}</span>
            </span>
          </div>
          <div class="split-actions">
            <a class="btn btn-sm" :href="previewDialog.downloadUrl || '#'" target="_blank" rel="noreferrer">
              <el-icon class="legacy-icon"><Download /></el-icon> 下载
            </a>
            <button class="btn btn-secondary btn-sm" type="button" @click="closePreview">
              <el-icon class="legacy-icon"><Close /></el-icon> 关闭
            </button>
          </div>
        </div>
        <div id="attachment-preview-body" class="preview-modal-body">
          <iframe :src="previewDialog.previewUrl" title="附件预览"></iframe>
        </div>
        <span class="preview-resize-handle preview-resize-n" aria-hidden="true"></span>
        <span class="preview-resize-handle preview-resize-s" aria-hidden="true"></span>
        <span class="preview-resize-handle preview-resize-e" aria-hidden="true"></span>
        <span class="preview-resize-handle preview-resize-w" aria-hidden="true"></span>
        <span class="preview-resize-handle preview-resize-ne" aria-hidden="true"></span>
        <span class="preview-resize-handle preview-resize-nw" aria-hidden="true"></span>
        <span class="preview-resize-handle preview-resize-se" aria-hidden="true"></span>
        <span class="preview-resize-handle preview-resize-sw" aria-hidden="true"></span>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import { Back, Calendar, Check, Checked, Close, Delete, Download, Edit, InfoFilled, List, MagicStick, Memo, Paperclip, Plus, Upload, View } from '@element-plus/icons-vue'
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { createAIMaterialReview, createMaterialReview, listMaterialReviews, type TopicMaterialReview } from '../api/ai'
import { attachmentDownloadUrl, deleteAttachment, getAttachmentPreviewUrl, uploadAttachment } from '../api/attachments'
import {
  createMeetingActionItem,
  createTopicDecision,
  createTopicInMeeting,
  getMeeting,
  saveMeetingMinutes,
  updateMeetingStatusAction,
  updateMeetingActionItem,
  updateMyActionItemStatus,
  type Attachment,
  type MeetingActionItem,
  type Topic
} from '../api/meetings'
import { approveTopic, deleteTopic, rejectTopic, updateTopic } from '../api/topics'
import type { UserOption } from '../api/users'
import UserRemoteSelect from '../components/UserRemoteSelect.vue'
import { useAuthStore } from '../stores/auth'
import { actionStatusText, formatDateTime, meetingTimeText, statusText, topicStatusText, workflowText } from '../utils/format'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

const detail = ref<Awaited<ReturnType<typeof getMeeting>> | null>(null)
const loading = ref(false)
const selectedTopic = ref<Topic | null>(null)
const viewMode = ref<'topics' | 'minutes'>('topics')
const fileInput = ref<HTMLInputElement | null>(null)
const selectedFileName = ref('')
const topicDialog = ref(false)
const reviewLoadingTopicId = ref<number | null>(null)
const detailEditMode = ref(false)
const followupQuickMode = ref<'decision' | 'action' | ''>('')

const topicCategoryOptions = ['提案', '决策', '同步', '风险']
const procurementScopeOptions = ['IDP', 'TPE', 'TPM', 'BEP']

const rejectComments = reactive<Record<number, string>>({})
const reviewsByTopic = reactive<Record<number, TopicMaterialReview[]>>({})

const minutesForm = reactive({ summary: '', decisions: '', action_items: '' })
const topicForm = reactive({ title: '', category: '提案', procurement_scope: 'IDP', owner: '', background: '', purpose: '', duration_minutes: 15 })
const topicEditForm = reactive({ title: '', category: '提案', procurement_scope: 'IDP', owner: '', background: '', purpose: '', duration_minutes: 15, status: 'pending' })
const materialReviewForm = reactive({ result: 'needs_revision', score: 80, summary: '', issues: '', suggestions: '' })
const decisionForm = reactive({ topic_id: null as number | null, decision_type: 'general', result: 'recorded', content: '' })
const actionItemForm = reactive({ topic_id: null as number | null, title: '', description: '', owner: '', owner_user_id: null as number | null, due_at: '', status: 'todo' })
const actionItemStatusDrafts = reactive<Record<number, string>>({})
const previewDialog = reactive({ open: false, filename: '', previewUrl: '', downloadUrl: '' })

const approvedTopics = computed<Topic[]>(() => detail.value?.topics || [])
const pendingTopics = computed<Topic[]>(() => detail.value?.pending_topics || [])
const allTopics = computed<Topic[]>(() => [...approvedTopics.value, ...pendingTopics.value])
const meetingStatus = computed(() => detail.value?.meeting.status || '')
const isMeetingCompleted = computed(() => meetingStatus.value === 'completed')
const isMeetingInProgress = computed(() => meetingStatus.value === 'in_progress')
const canReviewMeeting = computed(() => Boolean(detail.value?.permissions?.can_review))
const canOpenLiveMode = computed(() => Boolean(canReviewMeeting.value && ['agenda_locked', 'in_progress'].includes(meetingStatus.value)))
const canEditMeetingTopics = computed(() => Boolean(canReviewMeeting.value && ['draft', 'preparing', 'agenda_locked', 'in_progress'].includes(meetingStatus.value)))
const canManageMeetingAgenda = computed(() => Boolean(canReviewMeeting.value && ['draft', 'preparing'].includes(meetingStatus.value)))
const canApprovePendingTopics = computed(() => Boolean(canReviewMeeting.value && meetingStatus.value === 'preparing'))
const canEditMinutes = computed(() => Boolean(detail.value?.permissions?.can_edit_minutes && ['in_progress', 'completed'].includes(meetingStatus.value)))
const canManageFollowup = computed(() => Boolean(detail.value?.permissions?.can_manage_followup && ['in_progress', 'completed'].includes(meetingStatus.value)))
const canEditMaterialReview = computed(() => Boolean(canEditMeetingTopics.value && selectedTopic.value))
const canEnterDetailEdit = computed(() => Boolean(canEditMeetingTopics.value || canManageMeetingAgenda.value || canEditMinutes.value || canManageFollowup.value))
const canEditSelected = computed(() => {
  const topic = selectedTopic.value
  if (!topic) return false
  if (isMeetingCompleted.value) return false
  if (canReviewMeeting.value || detail.value?.permissions?.can_manage) return true
  return topic.created_by === auth.user?.id && ['draft', 'rejected', 'withdrawn'].includes(topic.workflow_status)
})
const minutesRecorded = computed(() => {
  const minutes = detail.value?.minutes
  return Boolean(minutes?.summary || minutes?.decisions || minutes?.action_items)
})
const selectedReadiness = computed(() => {
  const fallback = { score: 0, missing: ['基础信息', '背景/目的', '附件', '材料 Review'], review_passed: false }
  if (!selectedTopic.value) return fallback
  return detail.value?.topic_readiness?.[selectedTopic.value.id] || fallback
})
const latestReview = computed(() => {
  if (!selectedTopic.value) return null
  return reviewsByTopic[selectedTopic.value.id]?.[0] || null
})
const decisionGroups = computed(() => {
  const groups = new Map<string, { key: string; title: string; items: NonNullable<typeof detail.value>['decisions'] }>()
  for (const item of detail.value?.decisions || []) {
    const key = item.topic_id ? String(item.topic_id) : 'meeting'
    if (!groups.has(key)) groups.set(key, { key, title: topicTitle(item.topic_id), items: [] })
    groups.get(key)?.items.push(item)
  }
  return Array.from(groups.values())
})
const actionColumns = computed(() => {
  const columns = [
    { key: 'todo', title: '待处理', statuses: ['todo'], items: [] as NonNullable<typeof detail.value>['action_items'] },
    { key: 'doing', title: '进行中', statuses: ['doing'], items: [] as NonNullable<typeof detail.value>['action_items'] },
    { key: 'overdue', title: '已逾期', statuses: ['overdue'], items: [] as NonNullable<typeof detail.value>['action_items'] },
    { key: 'done', title: '已完成', statuses: ['done', 'closed'], items: [] as NonNullable<typeof detail.value>['action_items'] }
  ]
  for (const item of detail.value?.action_items || []) {
    const column = columns.find((entry) => entry.statuses.includes(item.status)) || columns[0]
    column.items.push(item)
  }
  return columns
})
const preparationChecks = computed(() => {
  const meeting = detail.value?.meeting
  const readiness = detail.value?.readiness || { score: 0 }
  return [
    {
      key: 'time',
      label: '会议具体时间',
      hint: meeting?.planned_start_at && meeting?.planned_end_at ? meetingTimeText(meeting) : '需要补齐计划开始和结束时间',
      done: Boolean(meeting?.planned_start_at && meeting?.planned_end_at)
    },
    {
      key: 'participants',
      label: '参会人',
      hint: meeting?.participant_users?.length ? `${meeting.participant_users.length} 人已配置` : '建议维护参会人，便于会后开放权限和通知',
      done: Boolean(meeting?.participant_users?.length)
    },
    {
      key: 'topics',
      label: '议程 Topic',
      hint: approvedTopics.value.length ? `${approvedTopics.value.length} 个 Topic 已进入议程` : '至少需要一个 Topic 才能锁定议程',
      done: approvedTopics.value.length > 0
    },
    {
      key: 'readiness',
      label: '材料准备度',
      hint: `当前准备度 ${readiness.score || 0}%`,
      done: Number(readiness.score || 0) >= 70
    },
    {
      key: 'agenda',
      label: '议程锁定',
      hint: meeting?.agenda_locked_at || meeting?.status === 'agenda_locked' ? '已进入议程锁定或已记录实际锁定时间' : '会前建议锁定议程',
      done: Boolean(meeting?.agenda_locked_at || meeting?.status === 'agenda_locked')
    }
  ]
})

watch(selectedTopic, (topic) => {
  syncTopicEditForm(topic)
  if (topic) void ensureReviewLoaded(topic)
})

watch(detailEditMode, (open) => {
  // 退出详情编辑模式时同步关闭快速创建面板，避免查看态残留半编辑内容。
  if (!open) {
    followupQuickMode.value = ''
  }
})

watch(
  () => previewDialog.open,
  (open) => {
    document.body.classList.toggle('modal-open', open || topicDialog.value)
  }
)

watch(topicDialog, (open) => {
  document.body.classList.toggle('modal-open', open || previewDialog.open)
})

function openCopilot() {
  window.dispatchEvent(new CustomEvent('beo:open-copilot'))
}

function toggleDetailEditMode() {
  // 会议完成后编辑模式只服务于纪要模块，避免用户误以为 Topic 和材料仍可修改。
  if (!canEnterDetailEdit.value) return
  detailEditMode.value = !detailEditMode.value
  if (detailEditMode.value && isMeetingCompleted.value) {
    viewMode.value = 'minutes'
    void router.replace({ path: route.path, query: { view: 'minutes' } })
  }
}

function displayTopicStatus(topic: Topic) {
  return topic.workflow_status !== 'approved' ? workflowText(topic.workflow_status) : topicStatusText(topic.status)
}

function topicStatusClass(status?: string) {
  return status === 'done' || status === 'closed' ? 'presented' : status || 'pending'
}

function topicTitle(topicId?: number | null) {
  if (!topicId) return '会议级决议'
  return approvedTopics.value.find((topic) => topic.id === topicId)?.title || `Topic #${topicId}`
}

function syncActionOwnerFromSelected(user: UserOption | UserOption[] | null) {
  const selected = Array.isArray(user) ? user[0] : user
  if (selected) actionItemForm.owner = selected.display_name
}

function canUpdateActionStatus(item: MeetingActionItem) {
  // 管理类操作收进整体编辑模式；普通负责人只在会后推进自己的行动项状态。
  if (canManageFollowup.value) return detailEditMode.value
  return Boolean(detail.value?.permissions?.is_finished && item.owner_user_id === auth.user?.id)
}

function participantLabel(user: { display_name: string; dept?: string | null; group_name?: string | null }) {
  const meta = user.dept || user.group_name
  return meta ? `${user.display_name}（${meta}）` : user.display_name
}

function formatSize(value: number) {
  if (value < 1024 * 1024) return `${Math.max(1, Math.round(value / 1024))} KB`
  return `${(value / 1024 / 1024).toFixed(1)} MB`
}

function syncTopicEditForm(topic: Topic | null) {
  if (!topic) return
  Object.assign(topicEditForm, {
    title: topic.title,
    category: topic.category || '提案',
    procurement_scope: topic.procurement_scope || 'IDP',
    owner: topic.owner || '',
    background: topic.background || '',
    purpose: topic.purpose || '',
    duration_minutes: topic.duration_minutes || 15,
    status: topic.status || 'pending'
  })
}

function selectTopic(topic: Topic) {
  selectedTopic.value = topic
  viewMode.value = 'topics'
  void router.replace({ path: route.path, query: { topic_id: topic.id } })
}

function selectMinutes() {
  viewMode.value = 'minutes'
  void router.replace({ path: route.path, query: { view: 'minutes' } })
}

async function ensureReviewLoaded(topic: Topic) {
  if (reviewsByTopic[topic.id]) return
  reviewsByTopic[topic.id] = await listMaterialReviews(topic.id)
}

function reviewSourceText(value: string) {
  return ({ ai: 'AI', hoster: 'Hoster' } as Record<string, string>)[value] || value
}

function reviewResultText(value: string) {
  return ({ approved: '通过', needs_revision: '需补充' } as Record<string, string>)[value] || value
}

function resetMaterialReviewForm() {
  Object.assign(materialReviewForm, { result: 'needs_revision', score: 80, summary: '', issues: '', suggestions: '' })
}

async function saveMaterialReview() {
  if (!selectedTopic.value) return
  if (!canEditMaterialReview.value) {
    ElMessage.warning('当前会议状态不允许维护材料 Review')
    return
  }
  const review = await createMaterialReview(selectedTopic.value.id, materialReviewForm)
  ElMessage.success('材料 Review 已保存')
  reviewsByTopic[selectedTopic.value.id] = [review, ...(reviewsByTopic[selectedTopic.value.id] || [])]
  resetMaterialReviewForm()
  await load(selectedTopic.value.id)
}

async function runAIReview(topic: Topic) {
  if (!canEditMaterialReview.value) {
    ElMessage.warning('当前会议状态不允许发起 AI Review')
    return
  }
  reviewLoadingTopicId.value = topic.id
  try {
    const review = await createAIMaterialReview(topic.id)
    ElMessage.success('AI Review 已生成')
    reviewsByTopic[topic.id] = [review, ...(reviewsByTopic[topic.id] || [])]
    await load(topic.id)
  } finally {
    reviewLoadingTopicId.value = null
  }
}

async function approvePendingTopic(topic: Topic) {
  if (!canApprovePendingTopics.value) {
    ElMessage.warning('当前会议状态不允许审批 Topic')
    return
  }
  await approveTopic(topic.id, rejectComments[topic.id] || '通过')
  ElMessage.success('Topic 已通过')
  await load(topic.id)
}

async function rejectPendingTopic(topic: Topic) {
  if (!canApprovePendingTopics.value) {
    ElMessage.warning('当前会议状态不允许审批 Topic')
    return
  }
  const comment = (rejectComments[topic.id] || '').trim()
  if (!comment) {
    ElMessage.warning('请填写驳回原因')
    return
  }
  await rejectTopic(topic.id, comment)
  ElMessage.success('Topic 已驳回')
  await load()
}

function openTopicDialog() {
  if (!canManageMeetingAgenda.value) {
    ElMessage.warning('当前会议状态不允许新增 Topic')
    return
  }
  Object.assign(topicForm, { title: '', category: '提案', procurement_scope: 'IDP', owner: '', background: '', purpose: '', duration_minutes: 15 })
  topicDialog.value = true
}

async function createTopic() {
  if (!canManageMeetingAgenda.value) {
    ElMessage.warning('当前会议状态不允许新增 Topic')
    return
  }
  if (!topicForm.title.trim()) {
    ElMessage.warning('请填写 Topic 标题')
    return
  }
  const topic = await createTopicInMeeting(String(route.params.meetingNo), topicForm)
  ElMessage.success('Topic 已创建')
  topicDialog.value = false
  await load(topic.id)
}

async function saveSelectedTopic() {
  if (!selectedTopic.value) return
  if (!canEditSelected.value) {
    ElMessage.warning('当前会议状态不允许修改 Topic')
    return
  }
  const topic = await updateTopic(selectedTopic.value.id, topicEditForm)
  ElMessage.success('Topic 已保存')
  await load(topic.id)
}

async function removeTopic(topic: Topic) {
  if (!canManageMeetingAgenda.value) {
    ElMessage.warning('当前会议状态不允许删除 Topic')
    return
  }
  await ElMessageBox.confirm(`确定删除这个 Topic 吗？`, '删除确认', { type: 'warning' })
  await deleteTopic(topic.id)
  ElMessage.success('Topic 已删除')
  await load()
}

async function saveMinutes() {
  if (!canEditMinutes.value) {
    ElMessage.warning('当前会议状态不允许维护会议纪要')
    return
  }
  await saveMeetingMinutes(String(route.params.meetingNo), minutesForm)
  ElMessage.success('会议纪要已保存')
  await load()
}

async function runMeetingAction(action: string) {
  const warningActions = new Set(['end_meeting', 'cancel_meeting', 'unlock_agenda'])
  const actionText: Record<string, string> = {
    lock_agenda: '锁定议程',
    unlock_agenda: '解锁议程',
    start_meeting: '开始会议',
    end_meeting: '结束会议',
    cancel_meeting: '取消会议'
  }
  if (warningActions.has(action)) {
    await ElMessageBox.confirm(`确认${actionText[action] || '推进状态'}吗？`, '状态确认', { type: 'warning' })
  }
  await updateMeetingStatusAction(String(route.params.meetingNo), action)
  ElMessage.success(`${actionText[action] || '状态'}已更新`)
  await load(selectedTopic.value?.id)
}

async function createDecision() {
  if (!canManageFollowup.value) {
    ElMessage.warning('当前会议状态不允许维护决议')
    return
  }
  if (!decisionForm.content.trim()) {
    ElMessage.warning('请填写决议内容')
    return
  }
  await createTopicDecision(String(route.params.meetingNo), decisionForm)
  ElMessage.success('决议已记录')
  Object.assign(decisionForm, { topic_id: null, decision_type: 'general', result: 'recorded', content: '' })
  followupQuickMode.value = ''
  await load(selectedTopic.value?.id)
}

async function createActionItem() {
  if (!canManageFollowup.value) {
    ElMessage.warning('当前会议状态不允许维护行动项')
    return
  }
  if (!actionItemForm.title.trim()) {
    ElMessage.warning('请填写行动项标题')
    return
  }
  await createMeetingActionItem(String(route.params.meetingNo), {
    ...actionItemForm,
    due_at: actionItemForm.due_at || null
  })
  ElMessage.success('行动项已创建')
  Object.assign(actionItemForm, { topic_id: null, title: '', description: '', owner: '', owner_user_id: null, due_at: '', status: 'todo' })
  followupQuickMode.value = ''
  await load(selectedTopic.value?.id)
}

async function updateActionItemStatus(item: MeetingActionItem) {
  if (!canUpdateActionStatus(item)) {
    ElMessage.warning('当前状态下不可更新该行动项')
    return
  }
  const nextStatus = actionItemStatusDrafts[item.id] || item.status
  if (canManageFollowup.value) {
    await updateMeetingActionItem(String(route.params.meetingNo), item.id, {
      topic_id: item.topic_id || null,
      title: item.title,
      description: item.description || '',
      owner: item.owner || '',
      owner_user_id: item.owner_user_id || null,
      due_at: item.due_at || null,
      status: nextStatus
    })
  } else {
    await updateMyActionItemStatus(String(route.params.meetingNo), item.id, nextStatus)
  }
  ElMessage.success('行动项状态已更新')
  await load(selectedTopic.value?.id)
}

async function onFileChange(event: Event) {
  if (!selectedTopic.value) return
  if (!canEditSelected.value) {
    ElMessage.warning('当前会议状态不允许上传附件')
    return
  }
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return
  selectedFileName.value = file.name
  await uploadAttachment(selectedTopic.value.id, file)
  input.value = ''
  selectedFileName.value = ''
  ElMessage.success('附件已上传')
  await load(selectedTopic.value.id)
}

async function removeAttachment(attachment: Attachment) {
  if (!canEditSelected.value) {
    ElMessage.warning('当前会议状态不允许删除附件')
    return
  }
  await ElMessageBox.confirm('确认删除该附件？', '删除确认', { type: 'warning' })
  await deleteAttachment(attachment.id)
  ElMessage.success('附件已删除')
  if (selectedTopic.value) await load(selectedTopic.value.id)
}

async function previewAttachment(attachment: Attachment) {
  previewDialog.filename = attachment.original_filename
  previewDialog.previewUrl = await getAttachmentPreviewUrl(attachment.id)
  previewDialog.downloadUrl = attachmentDownloadUrl(attachment.id)
  previewDialog.open = true
}

function closePreview() {
  previewDialog.open = false
  previewDialog.previewUrl = ''
  previewDialog.downloadUrl = ''
  previewDialog.filename = ''
}

function changeEditDuration(delta: number) {
  topicEditForm.duration_minutes = Math.max(5, Math.min(180, Number(topicEditForm.duration_minutes || 15) + delta))
}

function changeCreateDuration(delta: number) {
  topicForm.duration_minutes = Math.max(5, Math.min(180, Number(topicForm.duration_minutes || 15) + delta))
}

function topicDurationText(topic: Topic) {
  if (typeof topic.actual_duration_seconds === 'number') return `实际 ${formatDuration(topic.actual_duration_seconds)}`
  return `计划 ${Math.max(1, topic.duration_minutes || 15)} 分钟`
}

function topicDurationTitle(topic: Topic) {
  const planned = `计划 ${Math.max(1, topic.duration_minutes || 15)} 分钟`
  if (typeof topic.actual_duration_seconds !== 'number') return planned
  const overrun = topic.overrun_seconds || 0
  return overrun > 0 ? `${planned}，实际 ${formatDuration(topic.actual_duration_seconds)}，超时 ${formatDuration(overrun)}` : `${planned}，实际 ${formatDuration(topic.actual_duration_seconds)}`
}

function topicDurationClass(topic: Topic) {
  return {
    finished: typeof topic.actual_duration_seconds === 'number',
    overrun: Boolean((topic.overrun_seconds || 0) > 0)
  }
}

function formatDuration(totalSeconds: number) {
  const seconds = Math.max(0, Math.round(totalSeconds))
  const minutes = Math.floor(seconds / 60)
  const rest = seconds % 60
  return minutes ? `${minutes}:${String(rest).padStart(2, '0')}` : `0:${String(rest).padStart(2, '0')}`
}

async function load(preferredTopicId?: number) {
  loading.value = true
  try {
    detail.value = await getMeeting(String(route.params.meetingNo))
    for (const item of detail.value.action_items || []) {
      actionItemStatusDrafts[item.id] = item.status
    }
    minutesForm.summary = detail.value.minutes?.summary || ''
    minutesForm.decisions = detail.value.minutes?.decisions || ''
    minutesForm.action_items = detail.value.minutes?.action_items || ''
    const topicId = preferredTopicId || Number(route.query.topic_id) || selectedTopic.value?.id
    selectedTopic.value = allTopics.value.find((topic) => topic.id === topicId) || approvedTopics.value[0] || pendingTopics.value[0] || null
    if (['minutes', 'followup'].includes(String(route.query.view || ''))) viewMode.value = 'minutes'
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  viewMode.value = ['minutes', 'followup'].includes(String(route.query.view || '')) ? 'minutes' : 'topics'
  void load()
})

onBeforeUnmount(() => {
  document.body.classList.remove('modal-open')
})
</script>
