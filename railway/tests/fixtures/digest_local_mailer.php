<?php
namespace PHPMailer\PHPMailer;

/** Record the message at the local transport boundary without sending mail. */
class PHPMailer {
    public $CharSet, $Subject, $Body, $AltBody = '';
    private $to;
    private $headers = array();
    private $transport = '';

    public function isMail() { $this->transport = 'local'; }
    public function isHTML($html) {}
    public function setFrom($email, $name) { $this->headers[] = "From: $name <$email>"; }
    public function addReplyTo($email) { $this->headers[] = "Reply-To: $email"; }
    public function addAddress($email) { $this->to = $email; }
    public function addCustomHeader($name, $value) { $this->headers[] = "$name: $value"; }

    public function send() {
        if (!empty($GLOBALS['__local_mail_failure'])) return false;
        $GLOBALS['__mails'][] = array('to' => $this->to, 'subject' => $this->Subject,
            'body' => $this->AltBody ?: $this->Body, 'headers' => $this->headers,
            'html' => $this->AltBody === '' ? '' : $this->Body, 'transport' => $this->transport);
        return true;
    }
}
